"use client";

import React from 'react';
import { SparklesIcon, UserIcon, DocumentDuplicateIcon, PencilIcon } from '@heroicons/react/24/outline';
import ActionBar from './ActionBar';
import MessageActions from './MessageActions';
import InlineCompanyCard from './InlineCompanyCard';

interface Company {
  id?: string;
  name: string;
  industry: string;
  location?: string;
  company_type?: string;
  size?: string;
  description?: string;
  website?: string;
  employee_count?: string;
  founded?: number;
  match_reasons?: string[];
  relevance_score?: number;
  source?: string;
}

interface PanelData {
  action: 'show_companies';
  companies: Company[];
  inline_display_count?: number;
  isNewSearch?: boolean;
  totalShown?: number;
}

interface Message {
  id: number;
  type: 'user' | 'bot';
  content: string;
  panel_data?: PanelData;
}

interface MessageBubbleProps {
  message: Message;
  isUser: boolean;
  showDivider?: boolean;
  onEditMessage?: (messageId: number, newContent: string) => void;
  onDeleteMessage?: (messageId: number) => void;
  onSaveCompany?: (company: Company) => void;
  savedCompanyIds?: string[];
}

const MessageBubble: React.FC<MessageBubbleProps> = ({
  message,
  isUser,
  showDivider = false,
  onEditMessage,
  onDeleteMessage,
  onSaveCompany,
  savedCompanyIds = []
}) => {
  const [isEditing, setIsEditing] = React.useState(false);
  const [editContent, setEditContent] = React.useState(message.content);
  const [copied, setCopied] = React.useState(false);
  return (
    <div className="w-full">
      {/* Divider between user question and bot answer */}
      {showDivider && (
        <div className="w-full h-px my-6 message-divider" />
      )}
      
      <div className="group w-full">
        {/* Message Container - Both user and bot messages are left-aligned */}
        <div className="flex gap-4 w-full">
          {/* Avatar */}
          <div className="flex-shrink-0 mt-1">
            <div 
              className={`
                w-8 h-8 rounded-full flex items-center justify-center
                ${isUser 
                  ? 'message-avatar-user' 
                  : 'border message-avatar-bot'
                }
              `}
            >
              {isUser ? (
                <UserIcon className="w-4 h-4" />
              ) : (
                <SparklesIcon className="w-4 h-4" />
              )}
            </div>
          </div>

          {/* Message Content Area */}
          <div className="flex-1 min-w-0">
            {/* Message Content - No right-side actions */}
            {isEditing ? (
              <div className="space-y-3">
                <textarea
                  value={editContent}
                  onChange={(e) => setEditContent(e.target.value)}
                  className="w-full p-3 border border-gray-300 rounded-lg resize-none focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                  rows={Math.max(2, editContent.split('\n').length)}
                  placeholder="Edit your message..."
                  autoFocus
                />
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => {
                      if (editContent.trim() && editContent.trim() !== message.content) {
                        onEditMessage?.(message.id, editContent.trim());
                      }
                      setIsEditing(false);
                    }}
                    className="px-3 py-1.5 bg-blue-600 text-white rounded-md text-sm font-medium hover:bg-blue-700 transition-colors"
                  >
                    Save
                  </button>
                  <button
                    onClick={() => {
                      setEditContent(message.content);
                      setIsEditing(false);
                    }}
                    className="px-3 py-1.5 bg-gray-200 text-gray-700 rounded-md text-sm font-medium hover:bg-gray-300 transition-colors"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            ) : (
              <>
                {/* Split message content to insert company cards in the middle */}
                {(() => {
                  const hasCompanies = message.panel_data && message.panel_data.companies && message.panel_data.companies.length > 0;

                  if (hasCompanies) {
                    // Find the split point - look for tips/suggestions section markers
                    // These markers indicate content that should appear AFTER the company cards
                    // Order matters: check for double newline versions first, then single newline
                    const splitMarkers = [
                      '\n\nTo help you discover',  // Common intro to suggestions
                      '\nTo help you discover',    // Single newline version
                      'To help you discover',      // No newline version (start of paragraph)
                      '\n\n💡 What to try next:',
                      '\n💡 What to try next:',
                      '\n\n💡 Tip:',
                      '\n💡 Tip:',
                      '\n\nWould you like to',
                      '\nWould you like to'
                    ];

                    let introContent = message.content;
                    let tipsContent = '';

                    for (const marker of splitMarkers) {
                      const splitIndex = message.content.indexOf(marker);
                      if (splitIndex !== -1) {
                        introContent = message.content.substring(0, splitIndex);
                        tipsContent = message.content.substring(splitIndex);
                        break;
                      }
                    }

                    return (
                      <>
                        {/* Intro text before company cards */}
                        <div className="text-sm leading-relaxed whitespace-pre-wrap break-words message-content-text">
                          {introContent}
                        </div>

                        {/* Company Cards in the middle */}
                        <div className="mt-4 mb-4 space-y-3">
                          {message.panel_data.companies
                            .slice(0, message.panel_data.inline_display_count || 3)
                            .map((company, idx) => (
                              <InlineCompanyCard
                                key={company.id || `${company.name}-${idx}`}
                                company={company}
                                onSave={onSaveCompany}
                                isSaved={savedCompanyIds.includes(company.id || company.name)}
                              />
                            ))}
                        </div>

                        {/* Tips/suggestions after company cards */}
                        {tipsContent && (
                          <div className="text-sm leading-relaxed whitespace-pre-wrap break-words message-content-text">
                            {tipsContent}
                          </div>
                        )}
                      </>
                    );
                  }

                  // No companies - render message content as-is
                  return (
                    <div className="text-sm leading-relaxed whitespace-pre-wrap break-words message-content-text">
                      {message.content}
                    </div>
                  );
                })()}
              </>
            )}

            {/* Bottom Actions Row */}
            <div className="flex items-center justify-between mt-3 opacity-0 group-hover:opacity-100 transition-opacity duration-200">
              {isUser ? (
                /* User messages: Only Copy and Edit actions like ChatGPT/Perplexity */
                <div className="flex items-center justify-end flex-1 gap-1">
                  <button
                    onClick={async () => {
                      try {
                        await navigator.clipboard.writeText(message.content);
                        setCopied(true);
                        setTimeout(() => setCopied(false), 2000);
                      } catch (err) {
                        console.error('Failed to copy:', err);
                        // Fallback for older browsers
                        const textArea = document.createElement('textarea');
                        textArea.value = message.content;
                        document.body.appendChild(textArea);
                        textArea.select();
                        document.execCommand('copy');
                        document.body.removeChild(textArea);
                        setCopied(true);
                        setTimeout(() => setCopied(false), 2000);
                      }
                    }}
                    className="p-2 rounded-lg transition-all duration-200 hover:bg-gray-50 text-gray-500 hover:text-gray-700 relative"
                    aria-label={copied ? "Copied!" : "Copy message"}
                  >
                    <DocumentDuplicateIcon className="w-4 h-4" />
                    {copied && (
                      <div className="absolute -top-8 left-1/2 transform -translate-x-1/2 px-2 py-1 bg-green-600 text-white rounded text-xs whitespace-nowrap shadow-lg">
                        Copied!
                      </div>
                    )}
                  </button>
                  <button
                    onClick={() => setIsEditing(true)}
                    className="p-2 rounded-lg transition-all duration-200 hover:bg-gray-50 text-gray-500 hover:text-gray-700"
                    aria-label="Edit message"
                  >
                    <PencilIcon className="w-4 h-4" />
                  </button>
                </div>
              ) : (
                /* Bot messages: Full action bar like screenshot */
                <>
                  {/* Left side - Share, Export, Rewrite */}
                  <ActionBar
                    messageId={message.id}
                    messageContent={message.content}
                    isUser={isUser}
                  />

                  {/* Right side - Thumbs, Copy, Menu */}
                  <MessageActions
                    messageId={message.id}
                    messageContent={message.content}
                    isUser={isUser}
                    onDeleteMessage={onDeleteMessage}
                  />
                </>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default MessageBubble;