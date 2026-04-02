// components/ui/LoadingSpinner.tsx
"use client";

import React from 'react';
import { Spinner } from './ios-spinner';
import { cn } from '@/lib/utils';

interface LoadingSpinnerProps {
  size?: 'sm' | 'md' | 'lg' | 'xl' | '2xl';
  text?: string;
  className?: string;
}

const LoadingSpinner: React.FC<LoadingSpinnerProps> = ({ 
  size = 'md', 
  text = 'Loading...',
  className = ''
}) => {
  return (
    <div className={cn("flex flex-col items-center justify-center gap-4", className)}>
      <Spinner size={size} className="text-[var(--color-accent)]" />
      {text && (
        <p className="text-sm font-bold text-[var(--color-text-primary)] uppercase tracking-widest animate-pulse" style={{ fontFamily: 'var(--font-family-card)' }}>
          {text}
        </p>
      )}
    </div>
  );
};

export default LoadingSpinner;