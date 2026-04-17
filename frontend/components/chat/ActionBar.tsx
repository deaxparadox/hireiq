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
        group/btn flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg h-auto
        text-xs font-medium transition-all duration-200 cursor-pointer
        ${state === 'success'
          ? 'bg-green-50 text-green-600'
          : 'hover:bg-stone-100 text-stone-500 hover:text-stone-700'
        }
        active:scale-95 [&_svg]:size-auto
      `}
      aria-label={ariaLabel}
    >
      {state === 'loading' ? (
        <Loader2 className="w-3 h-3 animate-spin" strokeWidth={2} />
      ) : state === 'success' ? (
        <Check className="w-3 h-3" strokeWidth={2.5} />
      ) : (
        <Icon className="w-3 h-3 transition-transform duration-200 group-hover/btn:scale-110" strokeWidth={2} />
      )}
      <span className="text-[11px] tracking-wide">{state === 'success' ? 'Done' : label}</span>
    </Button>
  );

  return (
    <div className="flex items-center gap-0.5">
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