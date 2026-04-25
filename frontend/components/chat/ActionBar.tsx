"use client";

import React, { useState } from 'react';
import { Share2, Download, RefreshCw, Check, Loader2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { useToast } from '../ui/Toast';
import { debugError } from '../../lib/debugLog';

interface ActionBarProps {
  messageId: number;
  messageContent: string;
  isUser: boolean;
}

const ActionBar: React.FC<ActionBarProps> = ({ messageId, messageContent, isUser }) => {
  const toast = useToast();
  const [shareState, setShareState] = useState<'idle' | 'success'>('idle');
  const [exportState, setExportState] = useState<'idle' | 'loading' | 'success'>('idle');
  const [rewriteState, setRewriteState] = useState<'idle' | 'loading'>('idle');

  const handleShare = async () => {
    try {
      if (navigator.share) {
        await navigator.share({
          text: messageContent,
          title: 'Career Discovery Conversation'
        });
        toast.success('Shared', 'Content shared successfully.');
      } else {
        // Fallback: copy to clipboard
        await navigator.clipboard.writeText(messageContent);
        toast.success('Copied', 'Copied to clipboard.');
      }
    } catch (error) {
      // Check if user canceled the share dialog (this is normal behavior)
      if (error instanceof Error && (error.name === 'AbortError' || error.message.includes('canceled') || error.message.includes('cancelled'))) {
        // User canceled share - this is normal, don't show error
        return;
      }
      
      debugError('Error sharing:', error);
      // Fallback to clipboard for other errors
      try {
        await navigator.clipboard.writeText(messageContent);
        toast.info('Copied', 'Content copied to clipboard.');
      } catch (clipboardError) {
        debugError('Clipboard error:', clipboardError);
        toast.error('Share failed', 'Unable to share or copy content. Please try again.');
      }
    }
  };

  const handleExport = () => {
    try {
      const timestamp = new Date().toISOString().replace(/[:.]/g, '-');
      const filename = `career-advisor-response-${timestamp}.txt`;
      
      const content = `Career Advisor Bot Response\n` +
        `Generated: ${new Date().toLocaleString()}\n` +
        `Message ID: ${messageId}\n` +
        `${'='.repeat(50)}\n\n` +
        messageContent;
      
      const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      a.style.display = 'none';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      toast.success('Exported', 'Response exported successfully.');
    } catch (error) {
      debugError('Export failed:', error);
      toast.error('Export failed', 'Please try again.');
    }
  };

  const handleRewrite = async () => {
    try {
      // TODO: Implement actual rewrite API call
      // const response = await fetch('/api/chat/rewrite', { ... });
      toast.info('Coming soon', 'Rewrite functionality coming soon!');
    } catch (error) {
      debugError('Rewrite failed:', error);
      toast.error('Rewrite failed', 'Please try again.');
    }
  };

  // Button component for consistent styling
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
      className={`
        group/btn h-auto rounded-full border border-border/70 bg-muted/30 px-2.5 py-1.5
        text-[11px] font-medium transition-all duration-200 cursor-pointer
        ${state === 'success'
          ? 'border-green-200 bg-green-50 text-green-600'
          : 'text-muted-foreground hover:bg-muted/60 hover:text-foreground'
        }
        active:scale-95 [&_svg]:size-auto
      `}
      aria-label={ariaLabel}
    >
      {state === 'loading' ? (
        <Loader2 className="h-3.5 w-3.5 animate-spin" />
      ) : state === 'success' ? (
        <Check className="h-3.5 w-3.5" />
      ) : (
        <Icon className="h-3.5 w-3.5 transition-transform duration-200 group-hover/btn:scale-110" />
      )}
      <span className="tracking-wide">{state === 'success' ? 'Done' : label}</span>
    </Button>
  );

  return (
    <div className="flex origin-left flex-wrap items-center gap-1">
      <ActionButton
        onClick={async () => {
          await handleShare();
          setShareState('success');
          setTimeout(() => setShareState('idle'), 2000);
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
          setTimeout(() => setExportState('idle'), 2000);
        }}
        icon={Download}
        label="Export"
        state={exportState}
        ariaLabel="Export message"
      />

      {!isUser && (
        <ActionButton
          onClick={async () => {
            setRewriteState('loading');
            await handleRewrite();
            setRewriteState('idle');
          }}
          icon={RefreshCw}
          label="Rewrite"
          state={rewriteState}
          ariaLabel="Rewrite message"
        />
      )}
    </div>
  );
};

export default ActionBar;