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
  const handleShare = () => {
    if (navigator.share) {
      navigator.share({
        text: messageContent,
        title: 'Career Discovery Conversation'
      });
    } else {
      // Fallback: copy to clipboard
      navigator.clipboard.writeText(messageContent);
    }
  };

  const handleExport = () => {
    const blob = new Blob([messageContent], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `message-${messageId}.txt`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const handleRewrite = () => {
    // TODO: Implement rewrite functionality with your backend
    console.log('Rewrite message:', messageId);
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