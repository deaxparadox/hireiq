'use client';

import { useState, useEffect } from 'react';
import { X, Lightbulb } from 'lucide-react';
import { Button } from '@/components/ui/button';

const STORAGE_KEY = 'matches_onboarding_dismissed';

interface MatchesOnboardingProps {
  onExplore: () => void;
}

export default function MatchesOnboarding({ onExplore }: MatchesOnboardingProps) {
  const [dismissed, setDismissed] = useState(true); // Start hidden to prevent flash

  useEffect(() => {
    const isDismissed = localStorage.getItem(STORAGE_KEY) === 'true';
    setDismissed(isDismissed);
  }, []);

  const handleDismiss = () => {
    localStorage.setItem(STORAGE_KEY, 'true');
    setDismissed(true);
  };

  if (dismissed) return null;

  return (
    <div
      className="relative overflow-hidden rounded-2xl p-5 mb-8 border border-accent-light transition-all duration-300 shadow-sm hover:shadow-md"
      style={{
        background: 'linear-gradient(135deg, var(--color-accent-subtle) 0%, rgba(255, 255, 255, 0.9) 100%)',
      }}
    >
      {/* Decorative background element */}
      <div className="absolute top-0 right-0 -mt-4 -mr-4 w-24 h-24 bg-primary-light rounded-full blur-3xl opacity-20 pointer-events-none" />
      
      <div className="flex items-start justify-between relative z-10">
        <div className="flex gap-4">
          <div className="mt-1 flex-shrink-0 w-8 h-8 rounded-xl bg-card shadow-sm border border-primary-light flex items-center justify-center">
            <Lightbulb className="w-4 h-4 text-primary" />
          </div>
          
          <div>
            <h3
              className="font-bold text-foreground mb-1 text-[17px] tracking-tight font-card"
            >
              Your Top Matches
            </h3>
            <p className="text-sm text-secondary-foreground mb-4 leading-relaxed">
              We've identified these companies as elite fits for your profile and career goals.
            </p>
            
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-8 gap-y-2 mb-4">
              <div className="flex items-center gap-2 text-[13px] text-secondary-foreground">
                <div className="w-1.5 h-1.5 rounded-full bg-primary opacity-60" />
                <span>Save cards to your pipeline</span>
              </div>
              <div className="flex items-center gap-2 text-[13px] text-secondary-foreground">
                <div className="w-1.5 h-1.5 rounded-full bg-primary opacity-60" />
                <span>Click to visit company website</span>
              </div>
            </div>

            <div className="flex items-center gap-2 pt-1 border-t border-primary-light border-opacity-30">
              <span className="text-[13px] text-muted-foreground italic">Want more options?</span>
              <Button
                variant="link"
                onClick={onExplore}
                className="text-[13px] font-semibold text-primary hover:underline flex items-center gap-1 h-auto p-0"
              >
                Try Discover Explore
              </Button>
            </div>
          </div>
        </div>
        
        <Button
          variant="ghost"
          size="icon"
          onClick={handleDismiss}
          className="p-1.5 hover:bg-card hover:shadow-sm rounded-lg transition-all text-muted-foreground hover:text-secondary-foreground border border-transparent hover:border-border-light h-auto w-auto [&_svg]:size-auto"
          aria-label="Dismiss guide"
        >
          <X className="w-4 h-4" />
        </Button>
      </div>
    </div>
  );
}
