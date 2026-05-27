import React from 'react';
import { CheckCircle } from 'lucide-react';

interface ChecklistItemProps {
  done: boolean;
  label: string;
}

export default function ChecklistItem({ done, label }: ChecklistItemProps) {
  return (
    <li className={`flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm transition-colors duration-200 ${done ? 'bg-green-50/50' : 'hover:bg-muted/30'}`}>
      {done ? (
        <CheckCircle size={15} className="text-green-500 shrink-0" />
      ) : (
        <div className="w-[15px] h-[15px] rounded-full border-2 border-border shrink-0" />
      )}
      <span className={done ? 'text-muted-foreground line-through' : 'text-foreground'}>{label}</span>
    </li>
  );
}
