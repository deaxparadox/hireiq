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
import { submitThumbsUp, submitThumbsDown, createBookmark, submitReport } from '../../lib/userInteractionsApi';
import { useChat } from '../../hooks/useChat';

interface MessageActionsProps {
  messageId: number;
  messageContent: string;
  isUser: boolean;
  onDeleteMessage?: (messageId: number) => void;
}

const MessageActions: React.FC<MessageActionsProps> = ({ messageId, messageContent, isUser, onDeleteMessage }) => {
  const [feedback, setFeedback] = useState<'up' | 'down' | null>(null);
  const [showMenu, setShowMenu] = useState(false);
  const [copied, setCopied] = useState(false);
  
  // Get session ID from useChat hook
  const { sessionId } = useChat();

  const handleThumbsUp = async () => {
    const newFeedback = feedback === 'up' ? null : 'up';
    
    try {
      if (newFeedback === 'up') {
        const success = await submitThumbsUp(messageId, messageContent, sessionId);
        if (success) {
          setFeedback(newFeedback);
        }
      } else {
        // User is removing their thumbs up - we could implement this as an API call too
        setFeedback(newFeedback);
      }
    } catch (error) {
      console.error('Failed to send feedback:', error);
      // Don't change state on error
    }
  };

  const handleThumbsDown = async () => {
    const newFeedback = feedback === 'down' ? null : 'down';
    
    try {
      if (newFeedback === 'down') {
        const success = await submitThumbsDown(messageId, messageContent, sessionId);
        if (success) {
          setFeedback(newFeedback);
        }
      } else {
        // User is removing their thumbs down - we could implement this as an API call too
        setFeedback(newFeedback);
      }
    } catch (error) {
      console.error('Failed to send feedback:', error);
      // Don't change state on error
    }
  };

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(messageContent);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (err) {
      console.error('Failed to copy:', err);
      // Fallback for older browsers
      const textArea = document.createElement('textarea');
      textArea.value = messageContent;
      document.body.appendChild(textArea);
      textArea.select();
      document.execCommand('copy');
      document.body.removeChild(textArea);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const handleReport = async () => {
    try {
      await submitReport(messageId, messageContent, sessionId);
    } catch (error) {
      console.error('Failed to submit report:', error);
    }
    
    setShowMenu(false);
  };

  const handleDelete = async () => {
    if (confirm('Are you sure you want to delete this message? This action cannot be undone.')) {
      try {
        // TODO: Implement delete message API endpoint
        // For now, just trigger the parent callback
        onDeleteMessage?.(messageId);
        
        // Show success feedback
        const tempDiv = document.createElement('div');
        tempDiv.textContent = 'Message deleted successfully!';
        tempDiv.className = 'fixed top-4 right-4 bg-gray-600 text-white px-4 py-2 rounded-lg z-[1000]';
        document.body.appendChild(tempDiv);
        setTimeout(() => {
          document.body.removeChild(tempDiv);
        }, 2000);
        
      } catch (error) {
        console.error('Failed to delete message:', error);
        alert('Failed to delete message. Please try again.');
      }
    }
    
    setShowMenu(false);
  };

  const handleSources = async () => {
    try {
      // TODO: Implement sources API endpoint when ready
      // For now, show improved placeholder
      const sourcesWindow = window.open('', '_blank', 'width=700,height=500,scrollbars=yes');
      if (sourcesWindow) {
        sourcesWindow.document.write(`
          <html>
            <head>
              <title>Sources for Response #${messageId}</title>
              <style>
                body { 
                  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; 
                  padding: 20px; 
                  line-height: 1.6;
                  color: #374151;
                }
                .header { 
                  border-bottom: 2px solid #e5e7eb; 
                  padding-bottom: 16px; 
                  margin-bottom: 24px;
                }
                .source { 
                  margin-bottom: 16px; 
                  padding: 16px; 
                  border-left: 4px solid #3b82f6; 
                  background: #f8fafc; 
                  border-radius: 0 8px 8px 0;
                }
                .source-title { 
                  font-weight: 600; 
                  margin-bottom: 8px; 
                  color: #1f2937;
                }
                .source-url { 
                  color: #3b82f6; 
                  text-decoration: none; 
                }
                .placeholder { 
                  color: #6b7280; 
                  font-style: italic; 
                  background: #fef3c7;
                  padding: 16px;
                  border-radius: 8px;
                  border: 1px solid #fbbf24;
                }
                .coming-soon {
                  background: #dbeafe;
                  border: 1px solid #3b82f6;
                  color: #1e40af;
                  padding: 12px;
                  border-radius: 8px;
                  margin-top: 16px;
                  text-align: center;
                  font-weight: 500;
                }
              </style>
            </head>
            <body>
              <div class="header">
                <h2>Sources & References</h2>
                <p>Message ID: ${messageId}</p>
              </div>
              
              <div class="placeholder">
                <h3>⚠️ Feature in Development</h3>
                <p>The sources feature is being developed and will include:</p>
                <ul>
                  <li><strong>Company Database</strong> - References to our company data sources</li>
                  <li><strong>Industry Reports</strong> - Links to relevant industry analysis</li>
                  <li><strong>Career Resources</strong> - References to career guidance materials</li>
                  <li><strong>Statistical Data</strong> - Sources for salary and market data</li>
                  <li><strong>Academic Sources</strong> - Research papers and studies</li>
                </ul>
              </div>
              
              <div class="coming-soon">
                🚀 Coming Soon: Full source attribution and transparency
              </div>
            </body>
          </html>
        `);
      } else {
        alert('Please allow popups to view sources.');
      }
      
    } catch (error) {
      console.error('Failed to fetch sources:', error);
      alert('Failed to load sources. Please try again.');
    }
    
    setShowMenu(false);
  };

  const handleBookmark = async () => {
    try {
      await createBookmark(messageId, messageContent, sessionId, 'bot', {
        category: 'saved_responses'
      });
    } catch (error) {
      console.error('Failed to bookmark:', error);
    }
    
    setShowMenu(false);
  };

  return (
    <div className="flex items-center gap-1">
      {/* Thumbs Up */}
      <button
        onClick={handleThumbsUp}
        className={`p-2 rounded-lg transition-all duration-200 hover:bg-gray-50 ${
          feedback === 'up' ? 'text-green-600' : 'text-gray-500 hover:text-gray-700'
        }`}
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
        className={`p-2 rounded-lg transition-all duration-200 hover:bg-gray-50 ${
          feedback === 'down' ? 'text-red-600' : 'text-gray-500 hover:text-gray-700'
        }`}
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
        className="p-2 rounded-lg transition-all duration-200 hover:bg-gray-50 relative text-gray-500 hover:text-gray-700"
        aria-label={copied ? "Copied!" : "Copy message"}
      >
        <DocumentDuplicateIcon className="w-4 h-4" />
        {copied && (
          <div className="absolute -top-8 left-1/2 transform -translate-x-1/2 px-2 py-1 bg-green-600 text-white rounded text-xs whitespace-nowrap shadow-lg">
            Copied!
          </div>
        )}
      </button>

      {/* Three Dots Menu */}
      <div className="relative">
        <button
          onClick={() => setShowMenu(!showMenu)}
          className="p-2 rounded-lg transition-all duration-200 hover:bg-gray-50 text-gray-500 hover:text-gray-700"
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
            onSources={handleSources}
            onBookmark={handleBookmark}
            onClose={() => setShowMenu(false)}
            isUser={isUser}
            onDeleteMessage={onDeleteMessage}
          />
        )}
      </div>
    </div>
  );
};

export default MessageActions;