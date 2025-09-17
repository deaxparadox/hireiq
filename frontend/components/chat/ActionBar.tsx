"use client";

import React from 'react';
import { 
  ShareIcon, 
  DocumentArrowDownIcon, 
  ArrowPathIcon 
} from '@heroicons/react/24/outline';

interface ActionBarProps {
  messageId: number;
  messageContent: string;
  isUser: boolean;
}

const ActionBar: React.FC<ActionBarProps> = ({ messageId, messageContent, isUser }) => {
  const handleShare = async () => {
    try {
      if (navigator.share) {
        await navigator.share({
          text: messageContent,
          title: 'Career Discovery Conversation'
        });
        // Show success notification only if share actually completed
        const tempDiv = document.createElement('div');
        tempDiv.textContent = 'Content shared successfully!';
        tempDiv.className = 'fixed top-4 right-4 bg-green-600 text-white px-4 py-2 rounded-lg z-[1000]';
        document.body.appendChild(tempDiv);
        setTimeout(() => {
          document.body.removeChild(tempDiv);
        }, 2000);
      } else {
        // Fallback: copy to clipboard
        await navigator.clipboard.writeText(messageContent);
        // Show user feedback for fallback
        const tempDiv = document.createElement('div');
        tempDiv.textContent = 'Copied to clipboard!';
        tempDiv.className = 'fixed top-4 right-4 bg-green-600 text-white px-4 py-2 rounded-lg z-[1000]';
        document.body.appendChild(tempDiv);
        setTimeout(() => {
          document.body.removeChild(tempDiv);
        }, 2000);
      }
    } catch (error) {
      // Check if user canceled the share dialog (this is normal behavior)
      if (error instanceof Error && (error.name === 'AbortError' || error.message.includes('canceled') || error.message.includes('cancelled'))) {
        // User canceled share - this is normal, don't show error
        return;
      }
      
      console.error('Error sharing:', error);
      // Fallback to clipboard for other errors
      try {
        await navigator.clipboard.writeText(messageContent);
        const tempDiv = document.createElement('div');
        tempDiv.textContent = 'Content copied to clipboard!';
        tempDiv.className = 'fixed top-4 right-4 bg-blue-600 text-white px-4 py-2 rounded-lg z-[1000]';
        document.body.appendChild(tempDiv);
        setTimeout(() => {
          document.body.removeChild(tempDiv);
        }, 2000);
      } catch (clipboardError) {
        console.error('Clipboard error:', clipboardError);
        const tempDiv = document.createElement('div');
        tempDiv.textContent = 'Unable to share or copy content. Please try again.';
        tempDiv.className = 'fixed top-4 right-4 bg-red-600 text-white px-4 py-2 rounded-lg z-[1000]';
        document.body.appendChild(tempDiv);
        setTimeout(() => {
          document.body.removeChild(tempDiv);
        }, 3000);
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
      
      // Show success feedback
      const tempDiv = document.createElement('div');
      tempDiv.textContent = 'Response exported successfully!';
      tempDiv.className = 'fixed top-4 right-4 bg-blue-600 text-white px-4 py-2 rounded-lg z-[1000]';
      document.body.appendChild(tempDiv);
      setTimeout(() => {
        document.body.removeChild(tempDiv);
      }, 2000);
      
    } catch (error) {
      console.error('Export failed:', error);
      alert('Failed to export response. Please try again.');
    }
  };

  const handleRewrite = async () => {
    try {
      // Show loading state
      const loadingDiv = document.createElement('div');
      loadingDiv.textContent = 'Rewriting response...';
      loadingDiv.className = 'fixed top-4 right-4 bg-yellow-600 text-white px-4 py-2 rounded-lg z-[1000]';
      document.body.appendChild(loadingDiv);
      
      // TODO: Implement actual rewrite API call
      // const response = await fetch('/api/chat/rewrite', {
      //   method: 'POST',
      //   headers: { 'Content-Type': 'application/json' },
      //   body: JSON.stringify({ messageId, content: messageContent })
      // });
      
      // For now, show placeholder
      setTimeout(() => {
        document.body.removeChild(loadingDiv);
        const successDiv = document.createElement('div');
        successDiv.textContent = 'Rewrite functionality coming soon!';
        successDiv.className = 'fixed top-4 right-4 bg-blue-600 text-white px-4 py-2 rounded-lg z-[1000]';
        document.body.appendChild(successDiv);
        setTimeout(() => {
          document.body.removeChild(successDiv);
        }, 3000);
      }, 1000);
      
    } catch (error) {
      console.error('Rewrite failed:', error);
      alert('Failed to rewrite response. Please try again.');
    }
  };

  return (
    <div className="flex items-center gap-1">
      <button
        onClick={handleShare}
        className="flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-medium transition-all duration-200 hover:bg-gray-50 action-button-text"
        aria-label="Share message"
      >
        <ShareIcon className="w-4 h-4" />
        <span>Share</span>
      </button>

      <button
        onClick={handleExport}
        className="flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-medium transition-all duration-200 hover:bg-gray-50 action-button-text"
        aria-label="Export message"
      >
        <DocumentArrowDownIcon className="w-4 h-4" />
        <span>Export</span>
      </button>

      {!isUser && (
        <button
          onClick={handleRewrite}
          className="flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-medium transition-all duration-200 hover:bg-gray-50 action-button-text"
          aria-label="Rewrite message"
        >
          <ArrowPathIcon className="w-4 h-4" />
          <span>Rewrite</span>
        </button>
      )}
    </div>
  );
};

export default ActionBar;