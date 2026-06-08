'use client';

import React, { useRef, useEffect } from 'react';
import { Button } from '@/components/ui/button';

const SKIP_REASONS: { value: string; label: string }[] = [
  { value: 'too_junior',             label: 'Too junior' },
  { value: 'too_senior',             label: 'Too senior' },
  { value: 'wrong_skills',           label: 'Wrong skills' },
  { value: 'wrong_location',         label: 'Wrong location' },
  { value: 'compensation_mismatch',  label: 'Compensation mismatch' },
  { value: 'not_a_fit',              label: 'Not a fit' },
  { value: 'other',                  label: 'Other' },
];

interface SkipReasonDropdownProps {
  onSelect: (reason: string) => void;
  onCancel: () => void;
}

export default function SkipReasonDropdown({ onSelect, onCancel }: SkipReasonDropdownProps) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) {
        onCancel();
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [onCancel]);

  return (
    <div
      ref={ref}
      className="absolute z-10 top-full left-0 mt-1 w-52 bg-popover border border-border rounded-lg shadow-xl overflow-hidden animate-in fade-in zoom-in-95 duration-200"
    >
      <p className="px-3 py-2 text-xs font-medium text-muted-foreground border-b border-border">
        Why are you skipping?
      </p>
      {SKIP_REASONS.map((r) => (
        <Button
          key={r.value}
          variant="ghost"
          onClick={() => onSelect(r.value)}
          className="w-full justify-start rounded-none px-3 py-2 text-sm font-normal text-foreground hover:bg-muted"
        >
          {r.label}
        </Button>
      ))}
    </div>
  );
}
