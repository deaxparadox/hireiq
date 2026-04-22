// components/ui/LoadingSpinner.tsx
"use client";

import React from 'react';
import { Spinner } from '../custom-ui/ios-spinner';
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
      <Spinner size={size} className="text-primary" />
      {text && (
        <p className="text-sm font-bold text-foreground uppercase tracking-widest animate-pulse font-card">
          {text}
        </p>
      )}
    </div>
  );
};

export default LoadingSpinner;