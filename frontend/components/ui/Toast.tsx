// frontend/components/ui/Toast.tsx

'use client';

import React, { createContext, useContext, useState, useCallback, useEffect, useMemo } from 'react';
import { X, CheckCircle, AlertCircle, Info, AlertTriangle } from 'lucide-react';

// Toast types
type ToastType = 'success' | 'error' | 'info' | 'warning';

interface Toast {
  id: string;
  type: ToastType;
  title: string;
  message?: string;
  duration?: number;
  action?: {
    label: string;
    onClick: () => void;
  };
}

interface ToastContextType {
  toasts: Toast[];
  addToast: (toast: Omit<Toast, 'id'>) => string;
  removeToast: (id: string) => void;
  // Convenience methods
  success: (title: string, message?: string) => string;
  error: (title: string, message?: string) => string;
  info: (title: string, message?: string) => string;
  warning: (title: string, message?: string) => string;
}

const ToastContext = createContext<ToastContextType | undefined>(undefined);

// Generate unique ID. crypto.randomUUID() is the standard browser API for
// non-collidable IDs; falls back to a time-plus-random combo if the runtime
// lacks it (very old browsers, Safari before HTTPS). Audit F8 — removes the
// Math.random/Date.now mix that flagged as a hydration risk.
const generateId = () => {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `toast-${crypto.randomUUID()}`;
  }
  return `toast-${Date.now()}-${Math.random().toString(36).slice(2, 11)}`;
};

// Toast Provider Component
export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);

  const addToast = useCallback((toast: Omit<Toast, 'id'>) => {
    const id = generateId();
    const newToast: Toast = {
      ...toast,
      id,
      duration: toast.duration ?? 5000, // Default 5 seconds
    };

    setToasts((prev) => [...prev, newToast]);
    return id;
  }, []);

  const removeToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((toast) => toast.id !== id));
  }, []);

  // Convenience methods
  const success = useCallback(
    (title: string, message?: string) => addToast({ type: 'success', title, message }),
    [addToast]
  );

  const error = useCallback(
    (title: string, message?: string) => addToast({ type: 'error', title, message, duration: 7000 }),
    [addToast]
  );

  const info = useCallback(
    (title: string, message?: string) => addToast({ type: 'info', title, message }),
    [addToast]
  );

  const warning = useCallback(
    (title: string, message?: string) => addToast({ type: 'warning', title, message, duration: 6000 }),
    [addToast]
  );

  // The actions object is fully memoized on functions that are themselves
  // stable across renders (all useCallback). Consumers that only use
  // `useToast()` to call `error()`/`success()`/etc. get a stable reference,
  // so a useEffect with `toast` in its deps does NOT re-fire on every toast
  // mutation. Without this we hit "Maximum update depth exceeded" whenever
  // an error toast is shown inside an effect that depends on `toast`.
  const value = useMemo(
    () => ({ toasts, addToast, removeToast, success, error, info, warning }),
    // `toasts` intentionally omitted: it's the mutable state, but no consumer
    // reads `useToast().toasts` — only the ToastContainer rendered here does,
    // and it receives it via prop. Keeping `toasts` out of deps means the
    // context value reference stays stable across toast mutations.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [addToast, removeToast, success, error, info, warning],
  );

  return (
    <ToastContext.Provider value={value}>
      {children}
      <ToastContainer toasts={toasts} removeToast={removeToast} />
    </ToastContext.Provider>
  );
}

// Hook to use toast
export function useToast() {
  const context = useContext(ToastContext);
  if (!context) {
    throw new Error('useToast must be used within a ToastProvider');
  }
  return context;
}

// Toast Container - renders all toasts
function ToastContainer({
  toasts,
  removeToast,
}: {
  toasts: Toast[];
  removeToast: (id: string) => void;
}) {
  return (
    <div
      aria-live="polite"
      aria-label="Notifications"
      className="fixed bottom-4 right-4 z-[9999] flex flex-col gap-3 pointer-events-none"
    >
      {toasts.map((toast) => (
        <ToastItem key={toast.id} toast={toast} onDismiss={() => removeToast(toast.id)} />
      ))}
    </div>
  );
}

// Individual Toast Item
function ToastItem({ toast, onDismiss }: { toast: Toast; onDismiss: () => void }) {
  const [isVisible, setIsVisible] = useState(false);
  const [isLeaving, setIsLeaving] = useState(false);

  // Animate in
  useEffect(() => {
    const timer = setTimeout(() => setIsVisible(true), 10);
    return () => clearTimeout(timer);
  }, []);

  // Auto dismiss
  useEffect(() => {
    if (toast.duration && toast.duration > 0) {
      const timer = setTimeout(() => {
        handleDismiss();
      }, toast.duration);
      return () => clearTimeout(timer);
    }
  }, [toast.duration]);

  const handleDismiss = () => {
    setIsLeaving(true);
    setTimeout(() => {
      onDismiss();
    }, 200);
  };

  const getIcon = () => {
    const iconClass = 'w-6 h-6 flex-shrink-0';
    switch (toast.type) {
      case 'success':
        return <CheckCircle className={`${iconClass} text-emerald-500`} />;
      case 'error':
        return <AlertCircle className={`${iconClass} text-red-500`} />;
      case 'warning':
        return <AlertTriangle className={`${iconClass} text-amber-500`} />;
      case 'info':
      default:
        return <Info className={`${iconClass} text-blue-500`} />;
    }
  };

  const getStyles = () => {
    const base = 'bg-card border-2 shadow-xl';
    switch (toast.type) {
      case 'success':
        return `${base} border-emerald-200`;
      case 'error':
        return `${base} border-red-200`;
      case 'warning':
        return `${base} border-amber-200`;
      case 'info':
      default:
        return `${base} border-blue-200`;
    }
  };

  return (
    <div
      role="alert"
      className={`
        pointer-events-auto max-w-md w-full rounded-xl p-5
        transition-all duration-200 ease-out
        ${getStyles()}
        ${isVisible && !isLeaving
          ? 'opacity-100 translate-x-0'
          : 'opacity-0 translate-x-4'
        }
      `}
    >
      <div className="flex gap-3">
        {getIcon()}
        <div className="flex-1 min-w-0">
          <p className="text-base font-semibold text-foreground">{toast.title}</p>
          {toast.message && (
            <p className="mt-1 text-sm text-secondary-foreground">{toast.message}</p>
          )}
          {toast.action && (
            <button
              onClick={() => {
                toast.action?.onClick();
                handleDismiss();
              }}
              className="mt-2 text-sm font-semibold text-primary hover:text-primary/80 transition-colors"
            >
              {toast.action.label}
            </button>
          )}
        </div>
        <button
          onClick={handleDismiss}
          className="flex-shrink-0 p-1 rounded-lg text-muted-foreground hover:text-secondary-foreground hover:bg-muted transition-colors"
          aria-label="Dismiss notification"
        >
          <X className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
}

export default ToastProvider;
