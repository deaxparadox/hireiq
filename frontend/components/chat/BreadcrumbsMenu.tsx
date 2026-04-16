"use client";

import React, { useEffect, useRef } from 'react';
import { AlertTriangle, Trash2, FileText, Bookmark } from 'lucide-react';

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

  // Menu item component for consistent styling
  const MenuItem = ({
    onClick,
    icon: Icon,
    label,
    variant = 'default',
    ariaLabel
  }: {
    onClick: () => void;
    icon: React.ElementType;
    label: string;
    variant?: 'default' | 'danger';
    ariaLabel: string;
  }) => (
    <button
      onClick={onClick}
      className={`
        w-full flex items-center gap-3 px-4 py-2.5 text-sm font-medium
        transition-all duration-200 active:scale-[0.98]
        ${variant === 'danger'
          ? 'text-red-600 hover:bg-red-50'
          : 'text-[var(--color-text-secondary)] hover:bg-[var(--color-background)] hover:text-[var(--color-text-primary)]'
        }
      `}
      role="menuitem"
      aria-label={ariaLabel}
    >
      <Icon className="w-4 h-4" strokeWidth={2} />
      <span>{label}</span>
    </button>
  );

  return (
    <div
      ref={menuRef}
      className="absolute right-0 top-full mt-1.5 w-48 py-1.5 bg-white rounded-xl
        shadow-lg border border-[var(--color-border-light)] z-50
        animate-in fade-in slide-in-from-top-1 duration-150"
      role="menu"
      aria-orientation="vertical"
      onKeyDown={handleKeyDown}
    >
      {!isUser && onBookmark && (
        <MenuItem
          onClick={onBookmark}
          icon={Bookmark}
          label="Bookmark"
          ariaLabel="Bookmark this answer"
        />
      )}

      {!isUser && onSources && (
        <MenuItem
          onClick={onSources}
          icon={FileText}
          label="Sources"
          ariaLabel="View sources"
        />
      )}

      {!isUser && (
        <MenuItem
          onClick={onReport}
          icon={AlertTriangle}
          label="Report"
          ariaLabel="Report this message"
        />
      )}

      {/* Divider before delete */}
      <div className="h-px my-1.5 mx-3 bg-[var(--color-border-light)]" />

      <MenuItem
        onClick={onDelete}
        icon={Trash2}
        label="Delete"
        variant="danger"
        ariaLabel="Delete this message"
      />
    </div>
  );
};

export default BreadcrumbsMenu;