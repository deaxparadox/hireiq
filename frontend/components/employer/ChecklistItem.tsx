import React from 'react';
import { CheckCircle } from 'lucide-react';

interface ChecklistItemProps {
  done: boolean;
  label: string;
}

export default function ChecklistItem({ done, label }: ChecklistItemProps) {
  return (
    <li className="flex items-center gap-2 text-sm">
      {done ? (
        <CheckCircle size={15} className="text-green-500 shrink-0" />
      ) : (
        <div className="w-[15px] h-[15px] rounded-full border-2 border-border shrink-0" />
      )}
      <span className={done ? 'text-muted-foreground line-through' : 'text-foreground'}>{label}</span>
    </li>
  );
}
