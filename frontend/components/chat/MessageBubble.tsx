"use client";

import React from 'react';
import { Sparkles, User, Copy, Pencil, Check } from 'lucide-react';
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
  onSendMessage?: (message: string) => void;
}

const MessageBubble: React.FC<MessageBubbleProps> = ({
  message,
  isUser,
  showDivider = false,
  onEditMessage,
  onDeleteMessage,
  onSaveCompany,
  savedCompanyIds = [],
  onSendMessage
}) => {
  const [isEditing, setIsEditing] = React.useState(false);
  const [editContent, setEditContent] = React.useState(message.content);
  const [copied, setCopied] = React.useState(false);

  // Parse text and make quoted suggestions clickable (Perplexity-style subtle links)
  const renderClickableContent = (text: string) => {
    // Match patterns like "show me more" or 'companies in Amsterdam' (quoted text)
    const quotePattern = /"([^"]+)"/g;
    const parts: (string | React.ReactElement)[] = [];
    let lastIndex = 0;
    let match;

    while ((match = quotePattern.exec(text)) !== null) {
      // Add text before the match
      if (match.index > lastIndex) {
        parts.push(text.slice(lastIndex, match.index));
      }

      // Add clickable suggestion - subtle underlined link style like Perplexity
      const suggestion = match[1];
      parts.push(
        <button
          key={`suggestion-${match.index}`}
          onClick={() => onSendMessage?.(suggestion)}
          className="inline text-indigo-600 hover:text-indigo-700
            underline decoration-indigo-300 hover:decoration-indigo-500
            decoration-1 underline-offset-2
            transition-colors duration-150 cursor-pointer"
        >
          {suggestion}
        </button>
      );

      lastIndex = match.index + match[0].length;
    }

    // Add remaining text
    if (lastIndex < text.length) {
      parts.push(text.slice(lastIndex));
    }

    return parts.length > 0 ? parts : text;
  };

  return (
    <div className="w-full animate-in fade-in slide-in-from-bottom-2 duration-300">
      {/* Divider between user question and bot answer */}
      {showDivider && (
        <div className="w-full h-px my-6 message-divider opacity-50" />
      )}

      <div className="group w-full">
        {/* Message Container - Both user and bot messages are left-aligned */}
        <div className="flex gap-4 w-full">
          {/* Avatar with enhanced styling */}
          <div className="flex-shrink-0 mt-1">
            <div
              className={`
                w-8 h-8 rounded-full flex items-center justify-center
                transition-all duration-300 ease-out
                ${isUser
                  ? 'message-avatar-user hover:scale-105'
                  : 'border message-avatar-bot hover:border-indigo-300 hover:shadow-sm'
                }
              `}
            >
              {isUser ? (
                <User className="w-4 h-4" strokeWidth={2} />
              ) : (
                <Sparkles className="w-4 h-4 text-indigo-500" strokeWidth={2} />
              )}
            </div>
          </div>

          {/* Message Content Area */}
          <div className="flex-1 min-w-0">
            {/* Message Content - No right-side actions */}
            {isEditing ? (
              <div className="space-y-3 animate-in fade-in duration-200">
                <textarea
                  value={editContent}
                  onChange={(e) => setEditContent(e.target.value)}
                  className="w-full p-3 border border-gray-200 rounded-xl resize-none
                    focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-300
                    transition-all duration-200 text-sm leading-relaxed"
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
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-indigo-600 text-white
                      rounded-lg text-sm font-medium hover:bg-indigo-700
                      transition-all duration-200 active:scale-95"
                  >
                    <Check className="w-3.5 h-3.5" strokeWidth={2.5} />
                    Save
                  </button>
                  <button
                    onClick={() => {
                      setEditContent(message.content);
                      setIsEditing(false);
                    }}
                    className="px-3 py-1.5 bg-gray-100 text-gray-600 rounded-lg text-sm font-medium
                      hover:bg-gray-200 transition-all duration-200 active:scale-95"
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
                    // STRUCTURAL SOLUTION: Split after the first paragraph
                    // The first paragraph is always the intro (e.g., "I've found X companies...")
                    // Everything after goes below the company cards
                    // This is robust regardless of LLM response variations

                    const firstParagraphEnd = message.content.indexOf('\n\n');

                    let introContent: string;
                    let tipsContent: string;

                    if (firstParagraphEnd !== -1) {
                      // Split after first paragraph
                      introContent = message.content.substring(0, firstParagraphEnd);
                      tipsContent = message.content.substring(firstParagraphEnd);
                    } else {
                      // No paragraph break found - show all content as intro
                      introContent = message.content;
                      tipsContent = '';
                    }

                    return (
                      <>
                        {/* Intro text before company cards */}
                        <div className="text-sm leading-relaxed whitespace-pre-wrap break-words message-content-text">
                          {introContent}
                        </div>

                        {/* Company Cards in the middle - no bottom margin */}
                        <div className="mt-3 space-y-3">
                          {message.panel_data!.companies
                            .slice(0, message.panel_data!.inline_display_count || 3)
                            .map((company, idx) => (
                              <InlineCompanyCard
                                key={company.id || `${company.name}-${idx}`}
                                company={company}
                                onSave={onSaveCompany}
                                isSaved={savedCompanyIds.includes(company.id || company.name)}
                              />
                            ))}
                        </div>

                        {/* Tips/suggestions after company cards - with clickable quotes */}
                        {tipsContent && (
                          <div className="text-sm leading-relaxed break-words message-content-text mt-3 whitespace-pre-wrap">
                            {renderClickableContent(tipsContent.trim())}
                          </div>
                        )}
                      </>
                    );
                  }

                  // No companies - render message content with clickable suggestions
                  return (
                    <div className="text-sm leading-relaxed break-words message-content-text whitespace-pre-wrap">
                      {renderClickableContent(message.content)}
                    </div>
                  );
                })()}
              </>
            )}

            {/* Bottom Actions Row with smooth reveal */}
            <div className="flex items-center justify-between mt-3 opacity-0 group-hover:opacity-100 transition-all duration-300 ease-out translate-y-1 group-hover:translate-y-0">
              {isUser ? (
                /* User messages: Only Copy and Edit actions like ChatGPT/Perplexity */
                <div className="flex items-center justify-end flex-1 gap-0.5">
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
                    className={`
                      p-2 rounded-lg transition-all duration-200 relative
                      ${copied
                        ? 'bg-green-50 text-green-600'
                        : 'hover:bg-gray-100 text-gray-400 hover:text-gray-600'
                      }
                      active:scale-95
                    `}
                    aria-label={copied ? "Copied!" : "Copy message"}
                  >
                    {copied ? (
                      <Check className="w-4 h-4" strokeWidth={2.5} />
                    ) : (
                      <Copy className="w-4 h-4" strokeWidth={2} />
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
                  <button
                    onClick={() => setIsEditing(true)}
                    className="p-2 rounded-lg transition-all duration-200
                      hover:bg-gray-100 text-gray-400 hover:text-gray-600
                      active:scale-95"
                    aria-label="Edit message"
                  >
                    <Pencil className="w-4 h-4" strokeWidth={2} />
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