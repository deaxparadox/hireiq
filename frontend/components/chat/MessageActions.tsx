"use client";

import React, { useState } from 'react';
import { 
  HandThumbUpIcon, 
  HandThumbDownIcon, 
  DocumentDuplicateIcon,
  EllipsisHorizontalIcon
} from '@heroicons/react/24/outline';
import {
  HandThumbUpIcon as HandThumbUpSolid,
  HandThumbDownIcon as HandThumbDownSolid
} from '@heroicons/react/24/solid';
import BreadcrumbsMenu from './BreadcrumbsMenu';

interface MessageActionsProps {
  messageId: number;
  messageContent: string;
  isUser: boolean;
}

const MessageActions: React.FC<MessageActionsProps> = ({ messageId, messageContent, isUser }) => {
  const [feedback, setFeedback] = useState<'up' | 'down' | null>(null);
  const [showMenu, setShowMenu] = useState(false);
  const [copied, setCopied] = useState(false);

  const handleThumbsUp = () => {
    setFeedback(feedback === 'up' ? null : 'up');
    // TODO: Send feedback to backend
    console.log('Thumbs up for message:', messageId);
  };

  const handleThumbsDown = () => {
    setFeedback(feedback === 'down' ? null : 'down');
    // TODO: Send feedback to backend
    console.log('Thumbs down for message:', messageId);
  };

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(messageContent);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (err) {
      console.error('Failed to copy:', err);
    }
  };

  const handleReport = () => {
    // TODO: Implement report functionality
    console.log('Report message:', messageId);
    setShowMenu(false);
  };

  const handleDelete = () => {
    // TODO: Implement delete functionality
    console.log('Delete message:', messageId);
    setShowMenu(false);
  };

  return (
    <div className="flex items-center gap-1">
      {/* Thumbs Up */}
      <button
        onClick={handleThumbsUp}
        className={`
          p-2 rounded-lg transition-all duration-200 hover:bg-gray-50
          ${feedback === 'up' ? 'action-button-success' : 'action-button-muted'}
        `}
        aria-label="Like message"
        aria-pressed={feedback === 'up'}
      >
        {feedback === 'up' ? (
          <HandThumbUpSolid className="w-4 h-4" />
        ) : (
          <HandThumbUpIcon className="w-4 h-4" />
        )}
      </button>

      {/* Thumbs Down */}
      <button
        onClick={handleThumbsDown}
        className={`
          p-2 rounded-lg transition-all duration-200 hover:bg-gray-50
          ${feedback === 'down' ? 'action-button-error' : 'action-button-muted'}
        `}
        aria-label="Dislike message"
        aria-pressed={feedback === 'down'}
      >
        {feedback === 'down' ? (
          <HandThumbDownSolid className="w-4 h-4" />
        ) : (
          <HandThumbDownIcon className="w-4 h-4" />
        )}
      </button>

      {/* Copy */}
      <button
        onClick={handleCopy}
        className="p-2 rounded-lg transition-all duration-200 hover:bg-gray-50 relative action-button-muted"
        aria-label={copied ? "Copied!" : "Copy message"}
      >
        <DocumentDuplicateIcon className="w-4 h-4" />
        {copied && (
          <div className="absolute -top-8 left-1/2 transform -translate-x-1/2 px-2 py-1 rounded text-xs whitespace-nowrap copy-tooltip">
            Copied!
          </div>
        )}
      </button>

      {/* Breadcrumbs Menu */}
      <div className="relative">
        <button
          onClick={() => setShowMenu(!showMenu)}
          className="p-2 rounded-lg transition-all duration-200 hover:bg-gray-50 action-button-muted"
          aria-label="More options"
          aria-expanded={showMenu}
          aria-haspopup="menu"
        >
          <EllipsisHorizontalIcon className="w-4 h-4" />
        </button>

        {showMenu && (
          <BreadcrumbsMenu
            onReport={handleReport}
            onDelete={handleDelete}
            onClose={() => setShowMenu(false)}
            isUser={isUser}
          />
        )}
      </div>
    </div>
  );
};

export default MessageActions;