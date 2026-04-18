// frontend/components/profile/FloatingActionButtons.tsx
// Fixed-position Save / Next action buttons for ProfileModal

import React from 'react';
import { Button } from '@/components/ui/button';
import { Spinner } from '../custom-ui/ios-spinner';

interface FloatingActionButtonsProps {
  isSaving: boolean;
  userToken?: string;
  onSave: () => void;
  onNext: () => void;
  isLastTab: boolean;
  nextDisabled: boolean;
  nextTitle?: string;
}

export default function FloatingActionButtons({
  isSaving,
  userToken,
  onSave,
  onNext,
  isLastTab,
  nextDisabled,
  nextTitle,
}: FloatingActionButtonsProps) {
  return (
    <div className="fixed bottom-6 right-8 flex items-center gap-3 z-[60] p-2 rounded-[22px] animate-fade-in-up">
      <Button
        type="button"
        variant="outline"
        onClick={onSave}
        disabled={isSaving || !userToken}
        className="px-[18px] py-[9px] rounded-full cursor-pointer border-border bg-card/80 text-secondary-foreground font-bold text-[13px] hover:bg-card hover:shadow-md active:scale-95 uppercase tracking-wider flex items-center justify-center min-w-[140px] font-card h-auto"
      >
        {isSaving ? (
          <span className="inline-flex items-center gap-2">
            <Spinner size="sm" className="text-primary" />
            Saving
          </span>
        ) : (
          'Save'
        )}
      </Button>
      <Button
        type="button"
        onClick={onNext}
        disabled={nextDisabled}
        title={nextTitle}
        className="px-[18px] py-[9px] rounded-full font-bold cursor-pointer text-[13px] shadow-lg hover:opacity-90 hover:shadow-xl active:scale-95 uppercase tracking-wider flex items-center justify-center min-w-[140px] font-card bg-primary text-white h-auto"
      >
        {isSaving ? 'Saving...' : isLastTab ? 'Go to Matches' : 'Next'}
      </Button>
    </div>
  );
}
