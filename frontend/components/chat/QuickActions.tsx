"use client";

import React from 'react';
import { 
  SparklesIcon, 
  MagnifyingGlassIcon, 
  UserIcon, 
  ArrowPathIcon,
  InformationCircleIcon 
} from '@heroicons/react/24/outline';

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
    switch (type) {
      case 'primary':
        return <SparklesIcon className="w-4 h-4" />;
      case 'secondary':
        return <MagnifyingGlassIcon className="w-4 h-4" />;
      case 'info':
        return <InformationCircleIcon className="w-4 h-4" />;
      case 'profile':
        return <UserIcon className="w-4 h-4" />;
      default:
        return <ArrowPathIcon className="w-4 h-4" />;
    }
  };

  const getActionStyles = (type: string) => {
    const baseStyles = `
      inline-flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium
      transition-all duration-200 cursor-pointer border
      hover:transform hover:scale-105 focus:outline-none focus:ring-2 focus:ring-offset-2
      disabled:opacity-50 disabled:cursor-not-allowed disabled:transform-none
    `;

    switch (type) {
      case 'primary':
        return `${baseStyles} bg-blue-600 text-white border-blue-600 hover:bg-blue-700 focus:ring-blue-500`;
      case 'secondary':
        return `${baseStyles} bg-white text-gray-700 border-gray-300 hover:bg-gray-50 hover:border-gray-400 focus:ring-gray-500`;
      case 'info':
        return `${baseStyles} bg-indigo-50 text-indigo-700 border-indigo-200 hover:bg-indigo-100 focus:ring-indigo-500`;
      case 'profile':
        return `${baseStyles} bg-green-50 text-green-700 border-green-200 hover:bg-green-100 focus:ring-green-500`;
      default:
        return `${baseStyles} bg-gray-100 text-gray-700 border-gray-200 hover:bg-gray-200 focus:ring-gray-500`;
    }
  };

  const handleActionClick = (action: QuickAction) => {
    if (disabled || action.action !== 'send_message') return;
    onActionClick(action.payload);
  };

  return (
    <div className={`flex flex-wrap gap-2 mt-4 ${className}`}>
      {actions.map((action, index) => (
        <button
          key={`${action.type}-${index}`}
          onClick={() => handleActionClick(action)}
          disabled={disabled}
          className={getActionStyles(action.type)}
          title={action.payload} // Show full payload on hover
        >
          {getActionIcon(action.type)}
          <span>{action.label}</span>
        </button>
      ))}
    </div>
  );
};

export default QuickActions;