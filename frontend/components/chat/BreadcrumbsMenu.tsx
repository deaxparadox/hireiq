"use client";

import React, { useEffect, useRef } from 'react';
import { 
  ExclamationTriangleIcon, 
  TrashIcon,
  DocumentTextIcon,
  BookmarkIcon
} from '@heroicons/react/24/outline';

interface BreadcrumbsMenuProps {
  onReport: () => void;
  onDelete: () => void;
  onClose: () => void;
  isUser: boolean;
  onSources?: () => void;
  onBookmark?: () => void;
  onDeleteMessage?: (messageId: number) => void;
}

const BreadcrumbsMenu: React.FC<BreadcrumbsMenuProps> = ({ 
  onReport, 
  onDelete, 
  onClose, 
  isUser,
  onSources,
  onBookmark,
  onDeleteMessage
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
      className="absolute right-0 top-full mt-1 w-48 py-2 bg-white rounded-lg shadow-lg border border-gray-200 z-50"
      role="menu"
      aria-orientation="vertical"
      onKeyDown={handleKeyDown}
    >
      {!isUser && onBookmark && (
        <button
          onClick={onBookmark}
          className="w-full flex items-center gap-3 px-4 py-2 text-sm transition-colors duration-200 hover:bg-gray-50 text-gray-700"
          role="menuitem"
          aria-label="Bookmark this answer"
        >
          <BookmarkIcon className="w-4 h-4" />
          <span>Bookmark</span>
        </button>
      )}

      {!isUser && onSources && (
        <button
          onClick={onSources}
          className="w-full flex items-center gap-3 px-4 py-2 text-sm transition-colors duration-200 hover:bg-gray-50 text-gray-700"
          role="menuitem"
          aria-label="View sources"
        >
          <DocumentTextIcon className="w-4 h-4" />
          <span>Sources</span>
        </button>
      )}

      {!isUser && (
        <button
          onClick={onReport}
          className="w-full flex items-center gap-3 px-4 py-2 text-sm transition-colors duration-200 hover:bg-gray-50 text-gray-700"
          role="menuitem"
          aria-label="Report this message"
        >
          <ExclamationTriangleIcon className="w-4 h-4" />
          <span>Report</span>
        </button>
      )}
      
      <button
        onClick={onDelete}
        className="w-full flex items-center gap-3 px-4 py-2 text-sm transition-colors duration-200 hover:bg-red-50 text-red-600"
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