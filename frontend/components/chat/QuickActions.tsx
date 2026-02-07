"use client";

import React from 'react';
import { Sparkles, Search, User, RefreshCw, Info, ChevronRight } from 'lucide-react';

interface QuickAction {
  label: string;
  action: string;
  type: 'primary' | 'secondary' | 'info' | 'profile';
  payload: string;
}

interface QuickActionsProps {
  actions: QuickAction[];
  onActionClick: (payload: string) => void;
  disabled?: boolean;
  className?: string;
}

const QuickActions: React.FC<QuickActionsProps> = ({
  actions,
  onActionClick,
  disabled = false,
  className = ''
}) => {
  if (!actions || actions.length === 0) {
    return null;
  }

  const getActionIcon = (type: string) => {
    const iconProps = { className: "w-4 h-4", strokeWidth: 2 };
    switch (type) {
      case 'primary':
        return <Sparkles {...iconProps} />;
      case 'secondary':
        return <Search {...iconProps} />;
      case 'info':
        return <Info {...iconProps} />;
      case 'profile':
        return <User {...iconProps} />;
      default:
        return <RefreshCw {...iconProps} />;
    }
  };

  const getActionStyles = (type: string) => {
    const baseStyles = `
      group inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-sm font-medium
      transition-all duration-300 ease-out cursor-pointer border
      hover:-translate-y-0.5 hover:shadow-md
      focus:outline-none focus:ring-2 focus:ring-offset-2
      disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:translate-y-0 disabled:hover:shadow-none
      active:scale-[0.98]
    `;

    switch (type) {
      case 'primary':
        return `${baseStyles} bg-[var(--color-accent)] text-white border-[var(--color-accent)]
          hover:bg-[var(--color-accent-hover)] hover:border-[var(--color-accent-hover)] hover:shadow-[var(--color-accent-light)]
          focus:ring-[var(--color-accent)]`;
      case 'secondary':
        return `${baseStyles} bg-white text-gray-700 border-gray-200
          hover:bg-gray-50 hover:border-gray-300 hover:shadow-gray-100
          focus:ring-gray-400`;
      case 'info':
        return `${baseStyles} bg-[var(--color-accent-subtle)] text-[var(--color-accent)] border-[var(--color-accent-light)]
          hover:bg-[var(--color-accent-light)] hover:border-[var(--color-accent)] hover:shadow-[var(--color-accent-light)]
          focus:ring-[var(--color-accent)]`;
      case 'profile':
        return `${baseStyles} bg-emerald-50 text-emerald-700 border-emerald-100
          hover:bg-emerald-100 hover:border-emerald-200 hover:shadow-emerald-100
          focus:ring-emerald-400`;
      default:
        return `${baseStyles} bg-gray-50 text-gray-600 border-gray-200
          hover:bg-gray-100 hover:border-gray-300 hover:shadow-gray-100
          focus:ring-gray-400`;
    }
  };

  const handleActionClick = (action: QuickAction) => {
    if (disabled || action.action !== 'send_message') return;
    onActionClick(action.payload);
  };

  return (
    <div className={`flex flex-wrap gap-2.5 mt-4 ${className}`}>
      {actions.map((action, index) => (
        <button
          key={`${action.type}-${index}`}
          onClick={() => handleActionClick(action)}
          disabled={disabled}
          className={getActionStyles(action.type)}
          title={action.payload}
        >
          {getActionIcon(action.type)}
          <span className="tracking-wide">{action.label}</span>
          <ChevronRight className="w-3.5 h-3.5 opacity-0 -ml-1 group-hover:opacity-70 group-hover:ml-0 transition-all duration-200" strokeWidth={2.5} />
        </button>
      ))}
    </div>
  );
};

export default QuickActions;