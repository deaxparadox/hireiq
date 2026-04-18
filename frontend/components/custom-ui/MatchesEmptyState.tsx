"use client";

import React from 'react';
import { MessageSquare, User } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';

interface MatchesEmptyStateProps {
  onSignUp: () => void;
  onExplore: () => void;
  title?: string;
  description?: string;
}


const MatchesEmptyState: React.FC<MatchesEmptyStateProps> = ({
  onSignUp,
  onExplore,
  title = 'Get personalized company matches',
  description = "Tell us your skills and goals; we'll find companies that fit you, with reasons why.",
}) => {
  return (
    <Card className="w-full max-w-lg mx-auto border-border bg-card/80 p-10 text-center">
      <h3 className="font-serif text-2xl sm:text-3xl font-semibold text-foreground mb-3">
        {title}
      </h3>
      <p className="text-sm mb-8 max-w-md mx-auto text-muted-foreground">
        {description}
      </p>

      <div className="flex flex-col sm:flex-row gap-3 justify-center">
        <Button
          onClick={onSignUp}
          className="cursor-pointer gap-2 px-8 py-3.5 text-[15px] font-medium rounded-full transition-all active:scale-95 shadow-sm hover:shadow-md hover:opacity-85 bg-primary text-primary-foreground h-auto [&_svg]:size-auto"
        >
          <User size={16} />
          Sign up
        </Button>
        <Button
          variant="outline"
          onClick={onExplore}
          className="cursor-pointer gap-2 px-8 py-3.5 text-[15px] font-medium rounded-full transition-all active:scale-95 border border-border bg-transparent hover:bg-card hover:shadow-md text-secondary-foreground h-auto [&_svg]:size-auto"
        >
          <MessageSquare size={16} />
          Explore
        </Button>
      </div>

    </Card>
  );
};

export default MatchesEmptyState;
