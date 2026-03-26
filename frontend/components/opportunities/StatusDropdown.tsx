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

  const sizeClasses = size === 'xs'
    ? 'text-[8px] px-1.5 py-0.5'
    : size === 'sm'
      ? 'text-xs px-2 py-1'
      : 'text-sm px-3 py-1.5';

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
          flex items-center gap-1 rounded-md border font-medium transition-colors
          ${sizeClasses}
          ${config.bgColor} ${config.color} ${config.borderColor}
          ${disabled ? 'opacity-50 cursor-not-allowed' : 'hover:opacity-80 cursor-pointer'}
        `}
      >
        {config.label}
        <ChevronDown className={`w-3 h-3 transition-transform ${isOpen ? 'rotate-180' : ''}`} />
      </button>

      {isOpen && (
        <div role="listbox" aria-label="Status options" className="absolute z-[500] mt-1 w-32 py-1 rounded-lg border shadow-lg" style={{ backgroundColor: 'var(--color-card)', borderColor: 'var(--color-border)' }}>
          {STATUS_ORDER.map((s) => {
            const statusConfig = STATUS_CONFIG[s];
            const isSelected = s === status;
            return (
              <button
                key={s}
                role="option"
                aria-selected={isSelected}
                onClick={(e) => { e.stopPropagation(); handleSelect(s); }}
                className={`w-full px-2.5 py-2 text-left text-[8px] flex items-center justify-between transition-colors cursor-pointer hover:bg-[var(--color-border-light)] ${isSelected ? 'font-medium' : ''}`}
                style={{ color: 'var(--color-text-primary)' }}
              >
                <span className="flex items-center gap-2">
                  <span className={`w-1.5 h-1.5 rounded-full border ${statusConfig.bgColor} ${statusConfig.borderColor}`} />
                  <span className={statusConfig.color}>{statusConfig.label}</span>
                </span>
                {isSelected && <Check className="w-2.5 h-2.5" style={{ color: 'var(--color-accent)' }} />}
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
