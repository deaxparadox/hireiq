// frontend/components/custom-ui/ErrorAlert.tsx

import React from 'react';
import { AlertCircle } from 'lucide-react';
import { cn } from '@/lib/utils';

interface ErrorAlertProps extends React.HTMLAttributes<HTMLDivElement> {
  message: string;
  className?: string;
  icon?: boolean;
}

export default function ErrorAlert({ message, className, icon = false, ...props }: ErrorAlertProps) {
  return (
    <div
      role="alert"
      className={cn(
        'rounded-xl border border-destructive-light bg-destructive-light/40 px-4 py-3 text-sm text-destructive',
        icon && 'flex items-center gap-2',
        className
      )}
      {...props}
    >
      {icon && <AlertCircle className="h-4 w-4 shrink-0" aria-hidden />}
      <span>{message}</span>
    </div>
  );
}
