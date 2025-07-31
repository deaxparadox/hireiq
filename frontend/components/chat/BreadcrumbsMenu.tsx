"use client";

import React, { useEffect, useRef } from 'react';
import { 
  ExclamationTriangleIcon, 
  TrashIcon 
} from '@heroicons/react/24/outline';

interface BreadcrumbsMenuProps {
  onReport: () => void;
  onDelete: () => void;
  onClose: () => void;
  isUser: boolean;
}

const BreadcrumbsMenu: React.FC<BreadcrumbsMenuProps> = ({ 
  onReport, 
  onDelete, 
  onClose, 
  isUser 
}) => {
  const menuRef = useRef<HTMLDivElement>(null);

  // Close menu when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) {
        onClose();
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [onClose]);

  // Handle keyboard navigation
  const handleKeyDown = (event: React.KeyboardEvent) => {
    if (event.key === 'Escape') {
      onClose();
    }
  };

  return (
    <div
      ref={menuRef}
      className="absolute right-0 top-full mt-1 w-48 py-2 rounded-lg shadow-lg border z-50 breadcrumbs-menu-container"
      role="menu"
      aria-orientation="vertical"
      onKeyDown={handleKeyDown}
    >
      {!isUser && (
        <button
          onClick={onReport}
          className="w-full flex items-center gap-3 px-4 py-2 text-sm transition-colors duration-200 hover:bg-gray-50 breadcrumbs-menu-item"
          role="menuitem"
          aria-label="Report this message"
        >
          <ExclamationTriangleIcon className="w-4 h-4" />
          <span>Report</span>
        </button>
      )}
      
      <button
        onClick={onDelete}
        className="w-full flex items-center gap-3 px-4 py-2 text-sm transition-colors duration-200 hover:bg-red-50 breadcrumbs-menu-item-danger"
        role="menuitem"
        aria-label="Delete this message"
      >
        <TrashIcon className="w-4 h-4" />
        <span>Delete</span>
      </button>
    </div>
  );
};

export default BreadcrumbsMenu;