'use client';

import { useState, useEffect } from 'react';
import { X, Lightbulb } from 'lucide-react';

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
    <div className="bg-violet-50 border border-violet-200 rounded-xl p-4 mb-6">
      <div className="flex items-start justify-between">
        <div className="flex gap-3">
          <Lightbulb className="w-5 h-5 text-violet-600 mt-0.5" />
          <div>
            <h3 className="font-semibold text-violet-900 mb-1">Your Top Matches</h3>
            <p className="text-sm text-violet-700 mb-3">
              We picked these 8 companies based on your profile.
            </p>
            <ul className="text-sm text-violet-700 space-y-1">
              <li>Save = Add to your pipeline</li>
              <li>Click card = Visit company website</li>
              <li>
                Want more options?{' '}
                <button onClick={onExplore} className="underline font-medium">
                  Try Explore
                </button>
              </li>
            </ul>
          </div>
        </div>
        <button
          onClick={handleDismiss}
          className="p-1 hover:bg-violet-100 rounded transition-colors"
        >
          <X className="w-4 h-4 text-violet-400" />
        </button>
      </div>
    </div>
  );
}
