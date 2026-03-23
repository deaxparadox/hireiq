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
import { useAuth } from '../../hooks/useAuth';
import { useToast } from '../ui/Toast';
import { ConfirmModal } from '../ui/ConfirmModal';
import { debugError } from '../../lib/debugLog';
import { API_URL } from '@/lib/config';

interface ReminderWidgetProps {
  companyId?: string;
  onRefresh?: () => void;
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
}

const REMINDER_TYPES = [
  { value: 'follow_up', label: 'Follow Up' },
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

const ReminderWidget: React.FC<ReminderWidgetProps> = ({ companyId, onRefresh }) => {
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
    fetchReminders();
  }, [session?.access_token, companyId]);

  const fetchReminders = async () => {
    if (!session?.access_token) return;

    setLoading(true);
    setError(null);

    try {
      let url = `${API_URL}/api/tracking/reminders`;
      if (companyId) {
        url += `?company_id=${companyId}`;
      }

      const response = await fetch(url, {
        headers: {
          'Authorization': `Bearer ${session.access_token}`,
        },
      });

      if (!response.ok) {
        throw new Error('Failed to fetch reminders');
      }

      const data = await response.json();
      setReminders(data.reminders);
    } catch (err) {
      debugError('Error fetching reminders:', err);
      setError('Failed to load reminders');
    } finally {
      setLoading(false);
    }
  };

  const handleCreate = async () => {
    if (!session?.access_token || !formTitle || !formDueDate) return;

    setFormSubmitting(true);

    try {
      const dueAt = new Date(`${formDueDate}T${formDueTime}`).toISOString();

      const response = await fetch(`${API_URL}/api/tracking/reminders`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${session.access_token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          reminder_type: formType,
          title: formTitle,
          note: formNote || null,
          due_at: dueAt,
          company_id: companyId || null,
        }),
      });

      if (!response.ok) {
        throw new Error('Failed to create reminder');
      }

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
      const response = await fetch(`${API_URL}/api/tracking/reminders/${id}/complete`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${session.access_token}`,
        },
      });

      if (!response.ok) {
        throw new Error('Failed to complete reminder');
      }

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

      const response = await fetch(`${API_URL}/api/tracking/reminders/${id}/snooze`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${session.access_token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ snooze_until: snoozeUntil }),
      });

      if (!response.ok) {
        throw new Error('Failed to snooze reminder');
      }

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
      const response = await fetch(`${API_URL}/api/tracking/reminders/${id}`, {
        method: 'DELETE',
        headers: {
          Authorization: `Bearer ${session.access_token}`,
        },
      });
      if (!response.ok) {
        throw new Error('Failed to delete reminder');
      }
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
  const overdueReminders = reminders.filter(r => r.is_overdue && r.status === 'pending');
  const upcomingReminders = reminders.filter(r => !r.is_overdue && r.status !== 'completed');

  return (
    <>
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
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
          onClick={openCreateModal}
          className="flex items-center gap-2 px-5 py-2.5 bg-[var(--color-accent)] text-white rounded-full hover:bg-[var(--color-accent-hover)] transition-all shadow-sm hover:shadow-md active:scale-95 text-[12px] font-bold uppercase tracking-wider"
          style={{ fontFamily: 'var(--font-family-card)' }}
        >
          <Plus className="w-4 h-4" />
          New Reminder
        </button>
      </div>

      {loading ? (
        <div className="flex items-center justify-center py-20">
          <div className="w-6 h-6 border-2 border-[var(--color-accent)] border-t-transparent rounded-full animate-spin" />
        </div>
      ) : error ? (
        <div className="text-center py-20 rounded-xl border border-red-100 bg-red-50/30">
          <AlertCircle className="w-8 h-8 text-red-400 mx-auto mb-3" />
          <p className="text-sm font-bold text-red-600 uppercase tracking-tight">{error}</p>
          <button
            onClick={fetchReminders}
            className="mt-4 px-4 py-2 bg-white border border-red-200 text-red-600 rounded-lg font-bold text-xs uppercase tracking-wider hover:bg-red-50 transition-colors"
          >
            Try again
          </button>
        </div>
      ) : reminders.length === 0 ? (
        <div className="flex flex-col items-center text-center py-24 bg-white rounded-xl border border-[var(--color-border)] shadow-sm">
          <div className="w-16 h-16 rounded-2xl bg-[var(--color-accent-light)] flex items-center justify-center mb-6 shadow-inner">
            <Bell className="w-8 h-8 text-[var(--color-accent)]" />
          </div>
          <h3 className="text-[16px] font-bold text-[var(--color-text-primary)] mb-2" style={{ fontFamily: 'var(--font-family-card)' }}>
            No reminders yet
          </h3>
          <p className="text-sm text-[var(--color-text-muted)] max-w-xs leading-relaxed mb-6" style={{ fontFamily: 'var(--font-family-card)' }}>
            Set reminders to follow up with recruiters, prepare for interviews, and never miss a deadline.
          </p>
          <button
            onClick={openCreateModal}
            className="px-6 py-3 bg-[var(--color-accent)] text-white rounded-full hover:bg-[var(--color-accent-hover)] transition-all shadow-md active:scale-95 text-[13px] font-bold uppercase tracking-wider"
            style={{ fontFamily: 'var(--font-family-card)' }}
          >
            Create Your First Reminder
          </button>
        </div>
      ) : (
        <div className="space-y-8">
          {/* Overdue Section */}
          {overdueReminders.length > 0 && (
            <div>
              <div className="flex items-center gap-1.5 mb-4 opacity-100">
                <AlertCircle className="h-3.5 w-3.5 text-red-500" />
                <span 
                  className="font-bold uppercase tracking-wider text-red-600 text-[12px]"
                  style={{ fontFamily: 'var(--font-family-card)' }}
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
                  />
                ))}
              </div>
            </div>
          )}

          {/* Upcoming Section */}
          {upcomingReminders.length > 0 && (
            <div>
              <div className="flex items-center gap-1.5 mb-4 opacity-70">
                <Clock className="h-3.5 w-3.5 text-gray-400" />
                <span 
                  className="font-bold uppercase tracking-wider text-gray-500 text-[12px]"
                  style={{ fontFamily: 'var(--font-family-card)' }}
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
          <div className="bg-white rounded-[20px] w-full max-w-md mx-4 shadow-2xl overflow-hidden animate-modalScaleIn">
            <div className="flex items-center justify-between px-6 py-5 border-b border-gray-100">
              <h2 className="text-[18px] font-bold text-[var(--color-text-primary)]" style={{ fontFamily: 'var(--font-family-card)' }}>
                {editingReminder ? 'Edit Reminder' : 'New Reminder'}
              </h2>
              <button
                onClick={() => {
                  setShowCreateModal(false);
                  resetForm();
                }}
                className="p-1.5 hover:bg-gray-100 rounded-full transition-colors"
                aria-label="Close"
              >
                <X className="w-5 h-5 text-gray-400" />
              </button>
            </div>

            <div className="p-6 space-y-5">
              {/* Title */}
              <div>
                <label className="block font-bold uppercase tracking-wider text-gray-500 text-[11px] mb-2" style={{ fontFamily: 'var(--font-family-card)' }}>
                  Title *
                </label>
                <input
                  type="text"
                  value={formTitle}
                  onChange={(e) => setFormTitle(e.target.value)}
                  placeholder="e.g., Follow up with recruiter"
                  className="w-full px-4 py-2.5 border border-gray-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)] focus:border-transparent transition-all shadow-sm text-sm"
                  style={{ fontFamily: 'var(--font-family-card)' }}
                />
              </div>

              {/* Type */}
              <div>
                <label className="block font-bold uppercase tracking-wider text-gray-500 text-[11px] mb-2" style={{ fontFamily: 'var(--font-family-card)' }}>
                  Type
                </label>
                <div className="relative">
                  <select
                    value={formType}
                    onChange={(e) => setFormType(e.target.value)}
                    className="w-full px-4 py-2.5 border border-gray-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)] focus:border-transparent transition-all shadow-sm text-sm appearance-none bg-white"
                    style={{ fontFamily: 'var(--font-family-card)' }}
                  >
                    {REMINDER_TYPES.map((type) => (
                      <option key={type.value} value={type.value}>
                        {type.label}
                      </option>
                    ))}
                  </select>
                  <ChevronDown className="absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400 pointer-events-none" />
                </div>
              </div>

              {/* Due Date & Time */}
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block font-bold uppercase tracking-wider text-gray-500 text-[11px] mb-2" style={{ fontFamily: 'var(--font-family-card)' }}>
                    Date *
                  </label>
                  <input
                    type="date"
                    value={formDueDate}
                    onChange={(e) => setFormDueDate(e.target.value)}
                    className="w-full px-4 py-2.5 border border-gray-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)] focus:border-transparent transition-all shadow-sm text-sm"
                    style={{ fontFamily: 'var(--font-family-card)' }}
                  />
                </div>
                <div>
                  <label className="block font-bold uppercase tracking-wider text-gray-500 text-[11px] mb-2" style={{ fontFamily: 'var(--font-family-card)' }}>
                    Time
                  </label>
                  <input
                    type="time"
                    value={formDueTime}
                    onChange={(e) => setFormDueTime(e.target.value)}
                    className="w-full px-4 py-2.5 border border-gray-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)] focus:border-transparent transition-all shadow-sm text-sm"
                    style={{ fontFamily: 'var(--font-family-card)' }}
                  />
                </div>
              </div>

              {/* Note */}
              <div>
                <label className="block font-bold uppercase tracking-wider text-gray-500 text-[11px] mb-2" style={{ fontFamily: 'var(--font-family-card)' }}>
                  Note (optional)
                </label>
                <textarea
                  value={formNote}
                  onChange={(e) => setFormNote(e.target.value)}
                  placeholder="Additional details..."
                  rows={3}
                  className="w-full px-4 py-3 border border-gray-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-[var(--color-accent)] focus:border-transparent transition-all shadow-sm text-sm resize-none"
                  style={{ fontFamily: 'var(--font-family-card)' }}
                />
              </div>
            </div>

            <div className="flex items-center justify-end gap-3 px-6 py-5 bg-gray-50 border-t border-gray-100">
              <button
                onClick={() => {
                  setShowCreateModal(false);
                  resetForm();
                }}
                className="px-5 py-2.5 text-[13px] font-bold uppercase tracking-wider text-gray-500 hover:text-gray-700 transition-colors"
                style={{ fontFamily: 'var(--font-family-card)' }}
              >
                Cancel
              </button>
              <button
                onClick={handleCreate}
                disabled={!formTitle || !formDueDate || formSubmitting}
                className="px-6 py-2.5 bg-[var(--color-accent)] text-white rounded-full hover:bg-[var(--color-accent-hover)] transition-all shadow-md active:scale-95 disabled:opacity-50 disabled:cursor-not-allowed text-[13px] font-bold uppercase tracking-wider"
                style={{ fontFamily: 'var(--font-family-card)' }}
              >
                {formSubmitting ? 'Creating...' : 'Create Reminder'}
              </button>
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
}) => {
  return (
    <div
      className={`p-4 rounded-2xl border transition-all ${
        reminder.is_overdue
          ? 'border-red-200 bg-red-50/50 shadow-sm'
          : 'border-[var(--color-border)] bg-white hover:border-[var(--color-accent-subtle)] hover:shadow-md'
      }`}
    >
      <div className="flex items-start gap-4">
        {/* Complete Button */}
        <button
          onClick={() => onComplete(reminder.id)}
          role="checkbox"
          aria-checked={false}
          className={`w-5 h-5 rounded-full border-2 flex-shrink-0 mt-1 transition-all hover:scale-110 ${
            reminder.is_overdue
              ? 'border-red-300 hover:bg-green-100 hover:border-green-500'
              : 'border-[var(--color-border)] hover:bg-green-100 hover:border-green-500'
          }`}
          title="Mark complete"
        />

        {/* Content */}
        <div className="flex-1 min-w-0">
          <p className="text-[14px] font-bold text-[var(--color-text-primary)] leading-snug" style={{ fontFamily: 'var(--font-family-card)' }}>
            {reminder.title}
          </p>

          <div className="flex items-center gap-2 mt-1.5 flex-wrap">
            <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-gray-50 text-gray-500 border border-gray-100">
              {getReminderTypeLabel(reminder.reminder_type)}
            </span>

            {reminder.company_name && (
              <span 
                className="text-[11px] font-bold uppercase tracking-tight text-[var(--color-text-muted)] opacity-70"
                style={{ fontFamily: 'var(--font-family-card)' }}
              >
                {reminder.company_name}
              </span>
            )}
          </div>

          {reminder.note && (
            <p className="text-[12px] text-[var(--color-text-muted)] mt-1.5 line-clamp-2 leading-relaxed" style={{ fontFamily: 'var(--font-family-card)' }}>
              {reminder.note}
            </p>
          )}

          <div className="flex items-center gap-3 mt-3">
            <p className={`text-[11px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-md flex items-center gap-1.5 ${
              reminder.is_overdue ? 'bg-red-100 text-red-700 shadow-sm' : 'bg-gray-50 text-gray-500 border border-gray-100'
            }`}>
              <Calendar className="w-3.5 h-3.5" />
              {formatDueDate(reminder.due_at)}
              {reminder.is_overdue && ' • Overdue'}
            </p>
          </div>
        </div>

        {/* Actions */}
        <div className="flex items-center gap-1 self-start">
          {/* Snooze */}
          <div className="relative">
            <button
              onClick={() => setShowSnoozeMenu(showSnoozeMenu === reminder.id ? null : reminder.id)}
              className="p-2 hover:bg-gray-100 rounded-full text-gray-400 hover:text-[var(--color-accent)] transition-all"
              title="Snooze"
            >
              <AlarmClock className="w-4 h-4" />
            </button>

            {showSnoozeMenu === reminder.id && (
              <>
                <div
                  className="fixed inset-0 z-10"
                  onClick={() => setShowSnoozeMenu(null)}
                />
                <div className="absolute right-0 mt-2 w-40 bg-white rounded-xl shadow-xl border border-gray-100 z-20 py-1 animate-dropdownSlideIn">
                  {SNOOZE_OPTIONS.map((option) => (
                    <button
                      key={option.hours}
                      onClick={() => onSnooze(reminder.id, option.hours)}
                      className="w-full px-4 py-2 text-left text-[13px] font-medium text-gray-600 hover:bg-[var(--color-background)] hover:text-[var(--color-accent)] transition-colors"
                      style={{ fontFamily: 'var(--font-family-card)' }}
                    >
                      {option.label}
                    </button>
                  ))}
                </div>
              </>
            )}
          </div>

          {/* More Menu */}
          <div className="relative">
            <button
              onClick={() => setShowMoreMenu(showMoreMenu === reminder.id ? null : reminder.id)}
              className="p-2 hover:bg-gray-100 rounded-full text-gray-400 hover:text-gray-600 transition-all"
            >
              <MoreHorizontal className="w-4 h-4" />
            </button>

            {showMoreMenu === reminder.id && (
              <>
                <div
                  className="fixed inset-0 z-10"
                  onClick={() => setShowMoreMenu(null)}
                />
                <div className="absolute right-0 mt-2 w-36 bg-white rounded-xl shadow-xl border border-gray-100 z-20 py-1 animate-dropdownSlideIn">
                  <button
                    onClick={() => onDelete(reminder.id)}
                    className="w-full px-4 py-2 text-left text-[13px] font-bold text-red-600 hover:bg-red-50 transition-colors flex items-center gap-2"
                    style={{ fontFamily: 'var(--font-family-card)' }}
                  >
                    <Trash2 className="w-4 h-4" />
                    Delete
                  </button>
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
