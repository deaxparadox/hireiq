'use client';

import { Mic } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { Button } from '@/components/ui/button';

interface TalkToArikaButtonProps {
  roleId: string;
}

export function TalkToArikaButton({ roleId }: TalkToArikaButtonProps) {
  const router = useRouter();
  return (
    <Button
      onClick={() => router.push(`/employer/roles/${roleId}/arika`)}
      className="gap-1.5"
    >
      <Mic size={14} />
      Talk to Arika
    </Button>
  );
}
