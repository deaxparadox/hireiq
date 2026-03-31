// frontend/components/opportunities/StatusDropdown.tsx
// Quick status dropdown for company cards - Phase 1 Application Tracking

'use client';

import React, { useState, useRef, useEffect } from 'react';
import { ChevronDown, Check } from 'lucide-react';
import type { CompanyStatus } from './types';

interface StatusConfig {
  label: string;
  color: string;
  bgColor: string;
  borderColor: string;
}

const STATUS_CONFIG: Record<CompanyStatus, StatusConfig> = {
  interested: {
    label: 'Interested',
    color: 'text-gray-700',
    bgColor: 'bg-gray-100',
    borderColor: 'border-gray-300',
  },
  contacted: {
    label: 'Contacted',
    color: 'text-violet-700',
    bgColor: 'bg-violet-100',
    borderColor: 'border-violet-300',
  },
  applied: {
    label: 'Applied',
    color: 'text-blue-700',
    bgColor: 'bg-blue-100',
    borderColor: 'border-blue-300',
  },
  interviewing: {
    label: 'Interviewing',
    color: 'text-amber-700',
    bgColor: 'bg-amber-100',
    borderColor: 'border-amber-300',
  },
  offer: {
    label: 'Offer',
    color: 'text-green-700',
    bgColor: 'bg-green-100',
    borderColor: 'border-green-300',
  },
  rejected: {
    label: 'Rejected',
    color: 'text-red-700',
    bgColor: 'bg-red-100',
    borderColor: 'border-red-300',
  },
  withdrawn: {
    label: 'Withdrawn',
    color: 'text-gray-600',
    bgColor: 'bg-gray-200',
    borderColor: 'border-gray-400',
  },
  accepted: {
    label: 'Accepted',
    color: 'text-emerald-700',
    bgColor: 'bg-emerald-100',
    borderColor: 'border-emerald-300',
  },
};

// Status order for dropdown - flows naturally: interested → contacted → applied → ...
const STATUS_ORDER: CompanyStatus[] = [
  'interested',
  'contacted',  // After reaching out / waiting for reply
  'applied',
  'interviewing',
  'offer',
  'accepted',
  'rejected',
  'withdrawn',
];

interface StatusDropdownProps {
  status: CompanyStatus;
  onChange: (newStatus: CompanyStatus) => void;
  disabled?: boolean;
  size?: 'xs' | 'sm' | 'md';
}

export default function StatusDropdown({
  status,
  onChange,
  disabled = false,
  size = 'sm',
}: StatusDropdownProps) {
  const [isOpen, setIsOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  const config = STATUS_CONFIG[status] || STATUS_CONFIG.interested;

  // Close dropdown when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    };

    if (isOpen) {
      document.addEventListener('mousedown', handleClickOutside);
    }

    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, [isOpen]);

  const handleSelect = (newStatus: CompanyStatus) => {
    if (newStatus !== status) {
      onChange(newStatus);
    }
    setIsOpen(false);
  };

  const sizeClasses =
    size === 'xs'
      ? 'gap-0.5 text-[7px] leading-none px-1 py-0.5'
      : size === 'sm'
        ? 'gap-1 text-xs px-2 py-1'
        : 'gap-1 text-sm px-3 py-1.5';

  const chevronClass =
    size === 'xs'
      ? 'h-2.5 w-2.5 shrink-0'
      : size === 'sm'
        ? 'h-3 w-3 shrink-0'
        : 'h-3.5 w-3.5 shrink-0';

  const menuItemClasses =
    size === 'xs'
      ? 'px-2 py-1.5 text-left text-[7px] leading-tight'
      : size === 'sm'
        ? 'px-2.5 py-2 text-left text-xs'
        : 'px-3 py-2 text-left text-sm';

  const menuWidthClass = size === 'xs' ? 'w-[7.25rem]' : size === 'sm' ? 'w-32' : 'w-36';

  const dotClass = size === 'xs' ? 'h-1 w-1' : 'h-1.5 w-1.5';

  const checkClass = size === 'xs' ? 'h-2 w-2' : 'h-2.5 w-2.5';

  return (
    <div className="relative" ref={dropdownRef}>
      <button
        onClick={(e) => {
          e.stopPropagation();
          if (!disabled) setIsOpen(!isOpen);
        }}
        disabled={disabled}
        aria-haspopup="listbox"
        aria-expanded={isOpen}
        className={`
          flex items-center rounded-md border font-medium transition-colors
          ${sizeClasses}
          ${config.bgColor} ${config.color} ${config.borderColor}
          ${disabled ? 'opacity-50 cursor-not-allowed' : 'hover:opacity-80 cursor-pointer'}
        `}
      >
        {config.label}
        <ChevronDown className={`${chevronClass} transition-transform ${isOpen ? 'rotate-180' : ''}`} />
      </button>

      {isOpen && (
        <div
          role="listbox"
          aria-label="Status options"
          className={`absolute z-[500] mt-1 ${menuWidthClass} rounded-lg border py-0.5 shadow-lg`}
          style={{ backgroundColor: 'var(--color-card)', borderColor: 'var(--color-border)' }}
        >
          {STATUS_ORDER.map((s) => {
            const statusConfig = STATUS_CONFIG[s];
            const isSelected = s === status;
            return (
              <button
                key={s}
                role="option"
                aria-selected={isSelected}
                onClick={(e) => {
                  e.stopPropagation();
                  handleSelect(s);
                }}
                className={`flex w-full items-center justify-between transition-colors cursor-pointer hover:bg-[var(--color-border-light)] ${menuItemClasses} ${isSelected ? 'font-medium' : ''}`}
                style={{ color: 'var(--color-text-primary)' }}
              >
                <span className={`flex items-center ${size === 'xs' ? 'gap-1' : 'gap-2'}`}>
                  <span className={`shrink-0 rounded-full border ${dotClass} ${statusConfig.bgColor} ${statusConfig.borderColor}`} />
                  <span className={statusConfig.color}>{statusConfig.label}</span>
                </span>
                {isSelected && <Check className={`${checkClass} shrink-0`} style={{ color: 'var(--color-accent)' }} />}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}

// Export config for use in other components
export { STATUS_CONFIG };
