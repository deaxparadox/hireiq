import React from 'react';
import { AlertTriangle, RefreshCw } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

interface InlineErrorStateProps extends React.HTMLAttributes<HTMLDivElement> {
  title: string;
  message: string;
  onRetry?: () => void | Promise<void>;
  retryLabel?: string;
  className?: string;
}

export default function InlineErrorState({
  title,
  message,
  onRetry,
  retryLabel = 'Try again',
  className,
  ...props
}: InlineErrorStateProps) {
  return (
    <div
      role="alert"
      className={cn(
        'flex flex-col items-center justify-center rounded-sm border border-red-200 bg-red-50/70 px-6 py-10 text-center shadow-sm',
        className
      )}
      {...props}
    >
      <div className="flex h-11 w-11 items-center justify-center rounded-full border border-red-200 bg-white text-red-600">
        <AlertTriangle className="h-5 w-5" aria-hidden />
      </div>
      <h2 className="mt-4 text-base font-semibold text-foreground">{title}</h2>
      <p className="mt-2 max-w-md text-sm leading-6 text-muted-foreground">{message}</p>
      {onRetry && (
        <Button
          type="button"
          variant="secondary"
          onClick={onRetry}
          className="mt-5 inline-flex h-auto items-center gap-2 rounded-full px-4 py-2 text-[13px] font-semibold"
        >
          <RefreshCw className="h-4 w-4" aria-hidden />
          {retryLabel}
        </Button>
      )}
    </div>
  );
}
