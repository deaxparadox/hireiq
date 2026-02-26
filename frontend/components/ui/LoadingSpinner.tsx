// components/ui/LoadingSpinner.tsx
"use client";

import React from 'react';

interface LoadingSpinnerProps {
  size?: 'sm' | 'md' | 'lg';
  text?: string;
}

const LoadingSpinner: React.FC<LoadingSpinnerProps> = ({ 
  size = 'md', 
  text = 'Loading...' 
}) => {
  const sizeClasses = {
    sm: 'w-6 h-6',
    md: 'w-8 h-8',
    lg: 'w-12 h-12'
  };

  return (
    <div className="flex flex-col items-center justify-center gap-3">
      <div
        className={`${sizeClasses[size]} animate-spin rounded-full border-2 border-transparent`}
        style={{
          borderTopColor: 'var(--color-border)',
          borderRightColor: 'var(--color-border)',
          borderBottomColor: 'var(--color-border)',
          borderLeftColor: 'var(--color-accent)',
        }}
      />
      {text && (
        <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
          {text}
        </p>
      )}
    </div>
  );
};

export default LoadingSpinner;