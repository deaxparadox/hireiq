'use client';

import { Mic } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { useEmployerArika } from '@/contexts/EmployerArikaContext';

interface TalkToArikaButtonProps {
  roleId: string;  // required, not optional (ISSUE-05)
}

export function TalkToArikaButton({ roleId }: TalkToArikaButtonProps) {
  const { open, sessionStatus } = useEmployerArika();
  const isActive = sessionStatus === 'connecting' || sessionStatus === 'active';

  return (
    <Button
      size="sm"
      onClick={() => open(roleId)}
      disabled={isActive}
      className="gap-1.5"
    >
      <Mic size={14} />
      {isActive ? 'Session active…' : 'Talk to Arika'}
    </Button>
  );
}
