"use client";

import React, { useState } from 'react';
import { ThumbsUp, ThumbsDown, Copy, MoreHorizontal, Check } from 'lucide-react';
import BreadcrumbsMenu from './BreadcrumbsMenu';
import { submitThumbsUp, submitThumbsDown, createBookmark, submitReport } from '../../lib/userInteractionsApi';
import { useChat } from '../../hooks/useChat';
import { useToast } from '../ui/Toast';
import { debugError } from '../../lib/debugLog';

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
  
  const { sessionId } = useChat();
  const toast = useToast();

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
      debugError('Failed to send feedback:', error);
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
      debugError('Failed to send feedback:', error);
      // Don't change state on error
    }
  };

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(messageContent);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (err) {
      debugError('Failed to copy:', err);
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
      debugError('Failed to submit report:', error);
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
        debugError('Failed to delete message:', error);
        toast.error('Delete failed', 'Please try again.');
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
                  color: #52524D; /* --color-text-secondary */
                }
                .header {
                  border-bottom: 2px solid #E5E5E0; /* --color-border */
                  padding-bottom: 16px; 
                  margin-bottom: 24px;
                }
                .source { 
                  margin-bottom: 16px; 
                  padding: 16px; 
                  border-left: 4px solid #6C5CE7; /* --color-accent */
                  background: #FAFAF8; /* --color-background */
                  border-radius: 0 8px 8px 0;
                }
                .source-title { 
                  font-weight: 600; 
                  margin-bottom: 8px; 
                  color: #1A1A18; /* --color-text-primary */
                }
                .source-url {
                  color: #6C5CE7; /* --color-accent */
                  text-decoration: none; 
                }
                .placeholder { 
                  color: #8A8A82; /* --color-text-muted */
                  font-style: italic;
                  background: #FEF3C7; /* --color-warning-light */
                  padding: 16px;
                  border-radius: 8px;
                  border: 1px solid #F59E0B; /* --color-warning */
                }
                .coming-soon {
                  background: #EDE9FF; /* --color-accent-light */
                  border: 1px solid #6C5CE7; /* --color-accent */
                  color: #5B4BD5; /* --color-accent-hover */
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
        toast.warning('Popup blocked', 'Please allow popups to view sources.');
      }
      
    } catch (error) {
      debugError('Failed to fetch sources:', error);
      toast.error('Sources failed', 'Please try again.');
    }
    
    setShowMenu(false);
  };

  const handleBookmark = async () => {
    try {
      await createBookmark(messageId, messageContent, sessionId, 'bot', {
        category: 'saved_responses'
      });
    } catch (error) {
      debugError('Failed to bookmark:', error);
    }
    
    setShowMenu(false);
  };

  return (
    <div className="flex items-center gap-0.5">
      {/* Thumbs Up - Enhanced with micro-interactions */}
      <button
        onClick={handleThumbsUp}
        className={`
          p-2 rounded-lg transition-all duration-200 active:scale-90
          ${feedback === 'up'
            ? 'bg-green-50 text-green-600'
            : 'hover:bg-stone-100 text-stone-400 hover:text-stone-600'
          }
        `}
        aria-label="Like message"
        aria-pressed={feedback === 'up'}
      >
        <ThumbsUp
          className={`w-3.5 h-3.5 transition-all duration-200 ${feedback === 'up' ? 'scale-110' : ''}`}
          strokeWidth={feedback === 'up' ? 2.5 : 2}
          fill={feedback === 'up' ? 'currentColor' : 'none'}
        />
      </button>

      {/* Thumbs Down - Enhanced with micro-interactions */}
      <button
        onClick={handleThumbsDown}
        className={`
          p-2 rounded-lg transition-all duration-200 active:scale-90
          ${feedback === 'down'
            ? 'bg-red-50 text-red-500'
            : 'hover:bg-stone-100 text-stone-400 hover:text-stone-600'
          }
        `}
        aria-label="Dislike message"
        aria-pressed={feedback === 'down'}
      >
        <ThumbsDown
          className={`w-3.5 h-3.5 transition-all duration-200 ${feedback === 'down' ? 'scale-110' : ''}`}
          strokeWidth={feedback === 'down' ? 2.5 : 2}
          fill={feedback === 'down' ? 'currentColor' : 'none'}
        />
      </button>

      {/* Copy - Enhanced with success state */}
      <button
        onClick={handleCopy}
        className={`
          p-2 rounded-lg transition-all duration-200 relative active:scale-90
          ${copied
            ? 'bg-green-50 text-green-600'
            : 'hover:bg-stone-100 text-stone-400 hover:text-stone-600'
          }
        `}
        aria-label={copied ? "Copied!" : "Copy message"}
      >
        {copied ? (
          <Check className="w-3.5 h-3.5" strokeWidth={2.5} />
        ) : (
          <Copy className="w-3.5 h-3.5" strokeWidth={2} />
        )}
        {copied && (
          <div className="absolute -top-9 left-1/2 transform -translate-x-1/2
            px-2.5 py-1 bg-gray-900 text-white rounded-lg text-xs font-medium
            whitespace-nowrap shadow-lg animate-in fade-in slide-in-from-bottom-1 duration-150">
            Copied!
            <div className="absolute top-full left-1/2 -translate-x-1/2 -mt-1
              border-4 border-transparent border-t-gray-900" />
          </div>
        )}
      </button>

      {/* Three Dots Menu - Enhanced */}
      <div className="relative">
        <button
          onClick={() => setShowMenu(!showMenu)}
          className={`
            p-2 rounded-lg transition-all duration-200 active:scale-90
            ${showMenu
              ? 'bg-stone-100 text-stone-700'
              : 'hover:bg-stone-100 text-stone-400 hover:text-stone-600'
            }
          `}
          aria-label="More options"
          aria-expanded={showMenu}
          aria-haspopup="menu"
        >
          <MoreHorizontal className="w-3.5 h-3.5" strokeWidth={2} />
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