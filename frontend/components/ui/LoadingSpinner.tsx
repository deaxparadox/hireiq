// components/ui/LoadingSpinner.tsx
"use client";

import React from 'react';
import { Target } from 'lucide-react';

interface LoadingSpinnerProps {
  size?: 'sm' | 'md' | 'lg';
  text?: string;
  className?: string; // Support custom positioning
}

const LoadingSpinner: React.FC<LoadingSpinnerProps> = ({ 
  size = 'md', 
  text = 'Loading...',
  className = ''
}) => {
  // Scaling map for different sizes
  const sizes = {
    sm: { container: 'w-12 h-12', ring1: '-inset-1.5', ring2: '', icon: 'w-5 h-5', text: 'text-[11px]' },
    md: { container: 'w-20 h-20', ring1: '-inset-2.5', ring2: '', icon: 'w-10 h-10', text: 'text-sm' },
    lg: { container: 'w-24 h-24', ring1: '-inset-3', ring2: '', icon: 'w-12 h-12', text: 'text-base' }
  };

  const s = sizes[size];

  return (
    <div className={`flex flex-col items-center justify-center gap-6 ${className} animate-fade-in`}>
      {/* Animated Rotating Graphic */}
      <div className="relative">
        {/* Outer rotating ring */}
        <div className={`absolute ${s.ring1} rounded-full border-2 border-transparent border-t-[var(--color-accent)] border-r-[var(--color-accent)]/20 animate-spin duration-[2000ms]`} />
        
        {/* Core Icon Box */}
        <div className={`relative ${s.container} rounded-full bg-white border border-[var(--color-border)] shadow-xl flex items-center justify-center overflow-hidden`}>
          <div className="absolute inset-0 bg-gradient-to-tr from-[var(--color-accent)]/10 to-transparent" />
          <Target className={`${s.icon} text-[var(--color-accent)]`} strokeWidth={1.5} />
          
          {/* Inner spinning accent */}
          <div className="absolute inset-0 border-2 border-transparent border-b-[var(--color-accent)]/40 rounded-full animate-spin duration-[3000ms]" />
        </div>
      </div>

      {text && (
        <div className="space-y-2 text-center">
          <p className={`${s.text} font-bold text-[var(--color-text-primary)] uppercase tracking-widest`} style={{ fontFamily: 'var(--font-family-card)' }}>
            {text}
          </p>
          {/* Bouncing dots */}
          <div className="flex justify-center gap-1">
            {[0, 1, 2].map(i => (
              <div 
                key={i} 
                className="w-1 h-1 rounded-full bg-[var(--color-accent)]/60 animate-bounce" 
                style={{ animationDelay: `${i * 150}ms` }}
              />
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

export default LoadingSpinner;