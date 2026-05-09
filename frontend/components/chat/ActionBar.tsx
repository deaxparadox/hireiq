"use client";

import React, { useState } from 'react';
import { Share2, Download, Check, Loader2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { useToast } from '../ui/Toast';
import { debugError } from '../../lib/debugLog';

interface ActionBarProps {
  messageId: number;
  messageContent: string;
  isUser: boolean;
}

const ActionBar: React.FC<ActionBarProps> = ({
  messageId,
  messageContent,
  isUser
}) => {
  const toast = useToast();

  const [shareState, setShareState] = useState<'idle' | 'success'>('idle');

  const [exportState, setExportState] = useState<
    'idle' | 'loading' | 'success'
  >('idle');

  const handleShare = async () => {
    try {
      if (navigator.share) {
        await navigator.share({
          text: messageContent,
          title: 'Career Discovery Conversation'
        });

        toast.success('Shared', 'Content shared successfully.');
      } else {
        await navigator.clipboard.writeText(messageContent);

        toast.success('Copied', 'Copied to clipboard.');
      }
    } catch (error) {
      if (
        error instanceof Error &&
        (
          error.name === 'AbortError' ||
          error.message.includes('canceled') ||
          error.message.includes('cancelled')
        )
      ) {
        return;
      }

      debugError('Error sharing:', error);

      try {
        await navigator.clipboard.writeText(messageContent);

        toast.info('Copied', 'Content copied to clipboard.');
      } catch (clipboardError) {
        debugError('Clipboard error:', clipboardError);

        toast.error(
          'Share failed',
          'Unable to share or copy content. Please try again.'
        );
      }
    }
  };

  const handleExport = () => {
    try {
      const timestamp = new Date()
        .toISOString()
        .replace(/[:.]/g, '-');

      const filename = `career-advisor-response-${timestamp}.txt`;

      const content =
        `Career Advisor Bot Response\n` +
        `Generated: ${new Date().toLocaleString()}\n` +
        `Message ID: ${messageId}\n` +
        `${'='.repeat(50)}\n\n` +
        messageContent;

      const blob = new Blob(
        [content],
        { type: 'text/plain;charset=utf-8' }
      );

      const url = URL.createObjectURL(blob);

      const a = document.createElement('a');

      a.href = url;
      a.download = filename;
      a.style.display = 'none';

      document.body.appendChild(a);

      a.click();

      document.body.removeChild(a);

      URL.revokeObjectURL(url);

      toast.success(
        'Exported',
        'Response exported successfully.'
      );
    } catch (error) {
      debugError('Export failed:', error);

      toast.error(
        'Export failed',
        'Please try again.'
      );
    }
  };

  const iconClass =
    "min-h-0 min-w-0 !h-[15px] !w-[18px] stroke-[2] shrink-0";

  const ActionButton = ({
    onClick,
    icon: Icon,
    label,
    state = 'idle',
    ariaLabel
  }: {
    onClick: () => void;
    icon: React.ElementType;
    label: string;
    state?: 'idle' | 'loading' | 'success';
    ariaLabel: string;
  }) => (
    <Button
      variant="ghost"
      onClick={onClick}
      disabled={state === 'loading'}
      aria-label={ariaLabel}
      className={`
        group/btn
        h-6
        gap-1
        rounded-full
        border border-border/60
        bg-muted/20
        px-2
        py-2
        text-[8px]
        font-medium
        leading-none
        transition-all duration-200
        cursor-pointer
        active:scale-95
        ${
          state === 'success'
            ? 'border-green-200 bg-green-50 text-green-600'
            : 'text-muted-foreground hover:bg-muted/50 hover:text-foreground'
        }
      `}
    >
      {state === 'loading' ? (
        <Loader2 className={`${iconClass} animate-spin`} />
      ) : state === 'success' ? (
        <Check className={iconClass} />
      ) : (
        <Icon
          className={`${iconClass} transition-transform duration-200 group-hover/btn:scale-110`}
        />
      )}

      <span className="leading-none tracking-wide">
        {state === 'success' ? 'Done' : label}
      </span>
    </Button>
  );

  return (
    <div className="flex origin-left flex-wrap items-center gap-1">
      <ActionButton
        onClick={async () => {
          await handleShare();

          setShareState('success');

          setTimeout(() => {
            setShareState('idle');
          }, 2000);
        }}
        icon={Share2}
        label="Share"
        state={shareState}
        ariaLabel="Share message"
      />

      <ActionButton
        onClick={async () => {
          setExportState('loading');

          await handleExport();

          setExportState('success');

          setTimeout(() => {
            setExportState('idle');
          }, 2000);
        }}
        icon={Download}
        label="Export"
        state={exportState}
        ariaLabel="Export message"
      />
    </div>
  );
};

export default ActionBar;