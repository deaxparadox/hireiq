// frontend/components/settings/TasksModal.tsx
// Full-screen tasks modal matching ProfileModal structure

"use client";

import React, { useState } from 'react';
import { useRouter } from 'next/navigation';
import { X, CheckCircle2, Circle, ChevronRight, ListTodo, Target, Briefcase, FileText, ArrowLeft } from 'lucide-react';

interface TasksModalProps {
  isOpen: boolean;
  onClose: () => void;
  embedInPage?: boolean;
  backRoute?: string;
  /** When true, used inside UnifiedSettingsModal; only render content (no header). */
  hideHeader?: boolean;
}

interface Task {
  id: string;
  title: string;
  description: string;
  category: 'profile' | 'search' | 'application' | 'interview';
  priority: 'high' | 'medium' | 'low';
  completed: boolean;
}

const SAMPLE_TASKS: Task[] = [
  {
    id: '1',
    title: 'Complete your profile',
    description: 'Add your skills, experience, and career goals to get better job matches',
    category: 'profile',
    priority: 'high',
    completed: false,
  },
  {
    id: '2',
    title: 'Take Power Skills Assessment',
    description: 'Complete the 12-question quiz to identify your work style',
    category: 'profile',
    priority: 'medium',
    completed: false,
  },
  {
    id: '3',
    title: 'Upload your resume',
    description: 'Add your resume to auto-populate your experience',
    category: 'profile',
    priority: 'medium',
    completed: false,
  },
  {
    id: '4',
    title: 'Save 5 companies',
    description: 'Build your shortlist of interesting companies',
    category: 'search',
    priority: 'low',
    completed: false,
  },
  {
    id: '5',
    title: 'Set job preferences',
    description: 'Define your ideal role, location, and salary expectations',
    category: 'search',
    priority: 'high',
    completed: false,
  },
];

type TaskCategory = 'all' | 'profile' | 'search' | 'application' | 'interview';

const TABS: { key: TaskCategory; label: string; icon: typeof ListTodo }[] = [
  { key: 'all', label: 'All Tasks', icon: ListTodo },
  { key: 'profile', label: 'Profile', icon: Target },
  { key: 'search', label: 'Job Search', icon: Briefcase },
  { key: 'application', label: 'Applications', icon: FileText },
];

const TasksModal: React.FC<TasksModalProps> = ({ isOpen, onClose, embedInPage, backRoute, hideHeader }) => {
  const router = useRouter();
  const [tasks, setTasks] = useState<Task[]>(SAMPLE_TASKS);
  const [activeTab, setActiveTab] = useState<TaskCategory>('all');

  const handleBack = () => {
    if (backRoute) {
      router.push(backRoute);
    } else {
      onClose();
    }
  };

  const toggleTask = (taskId: string) => {
    setTasks(prev => prev.map(task =>
      task.id === taskId ? { ...task, completed: !task.completed } : task
    ));
  };

  const filteredTasks = tasks.filter(task => {
    if (activeTab === 'all') return true;
    return task.category === activeTab;
  });

  const completedCount = tasks.filter(t => t.completed).length;
  const progress = Math.round((completedCount / tasks.length) * 100);

  const getPriorityStyles = (priority: Task['priority']) => {
    switch (priority) {
      case 'high': return 'text-red-600 bg-red-50 border-red-100';
      case 'medium': return 'text-amber-600 bg-amber-50 border-amber-100';
      case 'low': return 'text-green-600 bg-green-50 border-green-100';
    }
  };

  if (!isOpen) return null;

  const wrapperClass = embedInPage
    ? 'flex-1 flex flex-col min-h-0 bg-[var(--color-card)]'
    : 'fixed inset-0 bg-white z-[100] flex flex-col animate-modalFadeIn';

  return (
    <div className={wrapperClass}>
      {!hideHeader && (
        <div className="px-6 py-4 border-b border-gray-200 bg-white">
          <div className="flex items-center gap-4">
            {embedInPage && (
              <button
                onClick={handleBack}
                aria-label="Back"
                className="p-2 hover:bg-gray-100 rounded-lg transition-colors"
              >
                <ArrowLeft className="w-5 h-5 text-gray-400 hover:text-gray-600" />
              </button>
            )}
          <h1 className="flex-1 text-2xl font-bold text-gray-900" style={{ fontFamily: 'var(--font-family-serif)' }}>Your Tasks</h1>
          {!embedInPage && (
            <button
              onClick={onClose}
              aria-label="Close"
              className="p-2 hover:bg-gray-100 rounded-lg transition-colors"
            >
              <X className="w-6 h-6 text-gray-400 hover:text-gray-600" />
            </button>
          )}
          </div>
        </div>
      )}

      {/* Tab Navigation */}
      <div className="border-b border-gray-200 bg-white">
        <nav className="flex px-6 gap-8">
          {TABS.map((tab) => (
            <button
              key={tab.key}
              className={`py-4 text-sm cursor-pointer font-medium border-b-2 transition-colors flex items-center gap-2 ${
                activeTab === tab.key
                  ? 'border-[var(--color-accent)] text-[var(--color-accent)]'
                  : 'border-transparent text-gray-500 hover:text-gray-700'
              }`}
              onClick={() => setActiveTab(tab.key)}
            >
              <tab.icon className="w-4 h-4" />
              {tab.label}
            </button>
          ))}
        </nav>
      </div>

      {/* Main Content */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left Sidebar */}
        <div className="w-72 flex-shrink-0 p-8 border-r border-[var(--color-border)]" style={{ backgroundColor: 'var(--color-card)' }}>
          <h2 className="text-lg font-semibold text-[var(--color-text-primary)] mb-2" style={{ fontFamily: 'var(--font-family-serif)' }}>
            Track Your Progress
          </h2>
          <p className="text-sm text-gray-500 leading-relaxed mb-6">
            Complete these tasks to optimize your job search and get better recommendations.
          </p>

          {/* Progress Card */}
          <div className="p-5 rounded-xl border border-gray-200 bg-gray-50">
            <div className="flex items-center justify-between text-sm mb-3">
              <span className="text-gray-600">Overall Progress</span>
              <span className="font-medium text-[var(--color-accent)]">{completedCount}/{tasks.length}</span>
            </div>
            <div className="h-2 bg-gray-200 rounded-full overflow-hidden">
              <div
                className="h-full bg-[var(--color-accent)] rounded-full transition-all duration-500"
                style={{ width: `${progress}%` }}
              />
            </div>
            <p className="text-xs text-gray-400 mt-3">
              {progress === 100
                ? 'All tasks completed!'
                : `${100 - progress}% remaining`}
            </p>
          </div>
        </div>

        {/* Right Content Area */}
        <div className="flex-1 overflow-y-auto p-8" style={{ backgroundColor: 'var(--landing-bg)' }}>
          <div className="max-w-2xl space-y-3">
            {filteredTasks.length === 0 ? (
              <div className="flex flex-col items-center justify-center py-16 text-gray-500">
                <CheckCircle2 className="w-16 h-16 mb-4 text-green-500" />
                <p className="font-medium text-lg" style={{ fontFamily: 'var(--font-family-serif)' }}>All tasks completed!</p>
                <p className="text-sm">Great job on your progress</p>
              </div>
            ) : (
              filteredTasks.map(task => (
                <div
                  key={task.id}
                  className={`p-5 rounded-xl border transition-all ${
                    task.completed
                      ? 'bg-gray-50 border-gray-100'
                      : 'bg-white border-gray-200 hover:border-gray-300'
                  }`}
                >
                  <div className="flex items-start gap-4">
                    <button
                      onClick={() => toggleTask(task.id)}
                      className="mt-0.5 flex-shrink-0 cursor-pointer"
                    >
                      {task.completed ? (
                        <CheckCircle2 className="w-6 h-6 text-green-500" />
                      ) : (
                        <Circle className="w-6 h-6 text-gray-300 hover:text-[var(--color-accent)] transition-colors" />
                      )}
                    </button>

                    <div className="flex-1 min-w-0">
                      <p className={`text-sm font-semibold ${task.completed ? 'text-gray-400 line-through' : 'text-gray-900'}`}>
                        {task.title}
                      </p>
                      <p className={`text-sm mt-1 ${task.completed ? 'text-gray-400' : 'text-gray-500'}`}>
                        {task.description}
                      </p>
                    </div>

                    <div className="flex items-center gap-3 flex-shrink-0">
                      <span className={`px-2.5 py-1 text-xs font-medium rounded-full border ${getPriorityStyles(task.priority)}`}>
                        {task.priority}
                      </span>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default TasksModal;
