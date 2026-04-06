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
    color: 'text-slate-500',
    bgColor: 'bg-slate-50',
    borderColor: 'border-slate-200',
  },
  contacted: {
    label: 'Contacted',
    color: 'text-cyan-600',
    bgColor: 'bg-cyan-50',
    borderColor: 'border-cyan-200',
  },
  applied: {
    label: 'Applied',
    color: 'text-blue-600',
    bgColor: 'bg-blue-50',
    borderColor: 'border-blue-200',
  },
  interviewing: {
    label: 'Interviewing',
    color: 'text-purple-600',
    bgColor: 'bg-purple-50',
    borderColor: 'border-purple-200',
  },
  offer: {
    label: 'Offer',
    color: 'text-emerald-600',
    bgColor: 'bg-emerald-50',
    borderColor: 'border-emerald-200',
  },
  rejected: {
    label: 'Rejected',
    color: 'text-rose-500',
    bgColor: 'bg-rose-50',
    borderColor: 'border-rose-200',
  },
  withdrawn: {
    label: 'Withdrawn',
    color: 'text-zinc-500',
    bgColor: 'bg-zinc-50',
    borderColor: 'border-zinc-200',
  },
  accepted: {
    label: 'Accepted',
    color: 'text-green-600',
    bgColor: 'bg-green-50',
    borderColor: 'border-green-200',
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
      ? 'gap-1 text-[10px] uppercase tracking-wider px-2 py-0.5'
      : size === 'sm'
        ? 'gap-1 text-[11px] uppercase tracking-wide px-2.5 py-1'
        : 'gap-1.5 text-[12px] uppercase tracking-wide px-3 py-1.5';

  const chevronClass =
    size === 'xs'
      ? 'h-4 w-4 shrink-0'
      : size === 'sm'
        ? 'h-2.5 w-2.5 shrink-0'
        : 'h-3 w-3 shrink-0';

  const menuItemClasses =
    size === 'xs'
      ? 'px-1 py-1.5 text-left text-[10px] leading-tight uppercase tracking-wider'
      : size === 'sm'
        ? 'px-2.5 py-2 text-left text-[11px] uppercase tracking-wide'
        : 'px-3 py-2 text-left text-[12px] uppercase tracking-wide';

  const menuWidthClass = size === 'xs' ? 'w-32' : size === 'sm' ? 'w-36' : 'w-42';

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
          flex items-center rounded-full border font-bold transition-all
          ${sizeClasses}
          ${config.bgColor} ${config.color} ${config.borderColor}
          ${disabled ? 'opacity-50 cursor-not-allowed' : 'hover:shadow-sm active:scale-95 cursor-pointer'}
        `}
        style={{ 
          fontFamily: 'var(--font-family-card)',
          transform: size === 'xs' ? 'scale(0.8)' : size === 'sm' ? 'scale(0.9)' : undefined,
          transformOrigin: 'right center'
        }}
      >
        <span className={`shrink-0 rounded-full border ${dotClass} ${config.bgColor} ${config.borderColor} shadow-inner opacity-70`} />
        <span 
          className="truncate"
          style={{ 
            transform: size === 'xs' ? 'scale(0.8)' : size === 'sm' ? 'scale(0.9)' : 'none', 
            transformOrigin: 'left center',
            display: 'inline-block'
          }}
        >
          {config.label}
        </span>
        <ChevronDown className={`${chevronClass} transition-transform duration-200 ${isOpen ? 'rotate-180' : ''} opacity-40`} />
      </button>

      {isOpen && (
        <div
          role="listbox"
          aria-label="Status options"
          className={`absolute z-[500] mt-1 right-0 ${menuWidthClass} rounded-xl border py-1 shadow-xl animate-in fade-in zoom-in-95 duration-200`}
          style={{ 
            backgroundColor: 'var(--color-card)', 
            borderColor: 'var(--color-border)',
          }}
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
                  <span 
                    className={statusConfig.color}
                    style={{ 
                      transform: size === 'xs' ? 'scale(0.8)' : size === 'sm' ? 'scale(0.9)' : 'none', 
                      transformOrigin: 'left center',
                      display: 'inline-block'
                    }}
                  >
                    {statusConfig.label}
                  </span>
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
