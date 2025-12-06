"use client";

import React, { useState } from 'react';
import { Copy, Pencil, Check, X } from 'lucide-react';
import ActionBar from './ActionBar';
import MessageActions from './MessageActions';
import InlineCompanyCard from './InlineCompanyCard';
import InlineRecruiterCard from './InlineRecruiterCard';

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

interface Recruiter {
  id: string;
  name: string;
  website?: string;
  logo_url?: string;
  description?: string;
  industries?: string[];
  countries?: string[];
  city?: string;
  email?: string;
  phone?: string;
  linkedin_url?: string;
  founded?: number;
  verified?: boolean;
}

interface PanelData {
  action: 'show_companies';
  companies: Company[];
  recruiters?: Recruiter[];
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
  showActions?: boolean;
  onEditMessage?: (messageId: number, newContent: string) => void;
  onDeleteMessage?: (messageId: number) => void;
  onSaveCompany?: (company: Company) => void;
  savedCompanyIds?: string[];
  onSendMessage?: (message: string) => void;
  userInitial?: string;
}

const MessageBubble: React.FC<MessageBubbleProps> = ({
  message,
  isUser,
  showDivider = false,
  showActions = true,
  onEditMessage,
  onDeleteMessage,
  onSaveCompany,
  savedCompanyIds = [],
  onSendMessage,
  userInitial = 'U'
}) => {
  const [isEditing, setIsEditing] = useState(false);
  const [editContent, setEditContent] = useState(message.content);
  const [copied, setCopied] = useState(false);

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
        {/* Message Container - Claude-style layout */}
        {isUser ? (
          /* User message: Claude-style - avatar INSIDE the gray bar */
          <div className="group/user">
            {isEditing ? (
              /* Edit mode */
              <div className="bg-gradient-to-r from-stone-100 to-stone-50 rounded-2xl px-4 py-3 border border-stone-200/50">
                <div className="flex items-start gap-3">
                  <div className="flex-shrink-0 w-7 h-7 rounded-full bg-gradient-to-br from-indigo-600 to-violet-600 text-white flex items-center justify-center text-xs font-semibold mt-0.5 shadow-sm">
                    {userInitial}
                  </div>
                  <div className="flex-1">
                    <textarea
                      value={editContent}
                      onChange={(e) => setEditContent(e.target.value)}
                      className="w-full p-2 border border-gray-300 rounded-lg resize-none bg-white
                        focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-400
                        text-sm leading-relaxed"
                      rows={Math.max(2, editContent.split('\n').length)}
                      autoFocus
                    />
                    <div className="flex items-center gap-2 mt-2">
                      <button
                        onClick={() => {
                          if (editContent.trim() && editContent.trim() !== message.content) {
                            onEditMessage?.(message.id, editContent.trim());
                          }
                          setIsEditing(false);
                        }}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-gray-800 text-white
                          rounded-lg text-xs font-medium hover:bg-gray-900 transition-colors"
                      >
                        <Check className="w-3.5 h-3.5" />
                        Save
                      </button>
                      <button
                        onClick={() => {
                          setEditContent(message.content);
                          setIsEditing(false);
                        }}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-white text-gray-600
                          rounded-lg text-xs font-medium hover:bg-gray-50 border border-gray-200 transition-colors"
                      >
                        <X className="w-3.5 h-3.5" />
                        Cancel
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            ) : (
              /* Display mode - with subtle gradient background */
              <div className="bg-gradient-to-r from-stone-100 to-stone-50 rounded-2xl px-4 py-3 border border-stone-200/50">
                <div className="flex items-center gap-3">
                  <div className="flex-shrink-0 w-7 h-7 rounded-full bg-gradient-to-br from-indigo-600 to-violet-600 text-white flex items-center justify-center text-xs font-semibold shadow-sm">
                    {userInitial}
                  </div>
                  <div className="flex-1 text-sm leading-relaxed text-stone-800">
                    {message.content}
                  </div>
                </div>
              </div>
            )}
            {/* User message actions - Copy & Edit (right aligned) */}
            {!isEditing && (
              <div className="flex items-center justify-end gap-1 mt-1.5 mr-1 opacity-0 group-hover/user:opacity-100 transition-opacity">
                <button
                  onClick={async () => {
                    await navigator.clipboard.writeText(message.content);
                    setCopied(true);
                    setTimeout(() => setCopied(false), 2000);
                  }}
                  className="p-1.5 rounded-md text-stone-400 hover:text-stone-600 hover:bg-stone-100 transition-colors"
                  title="Copy"
                >
                  {copied ? <Check className="w-3.5 h-3.5 text-green-500" /> : <Copy className="w-3.5 h-3.5" />}
                </button>
                <button
                  onClick={() => setIsEditing(true)}
                  className="p-1.5 rounded-md text-stone-400 hover:text-stone-600 hover:bg-stone-100 transition-colors"
                  title="Edit"
                >
                  <Pencil className="w-3.5 h-3.5" />
                </button>
              </div>
            )}
          </div>
        ) : (
          /* Bot message: Cat mascot avatar + content */
          <div className="w-full">
            {/* Bot avatar - Cat mascot */}
            <div className="flex items-start gap-3 mb-2">
              <div className="flex-shrink-0 w-7 h-7 rounded-full bg-gradient-to-br from-amber-400 to-orange-500 text-white flex items-center justify-center text-base shadow-sm">
                🐱
              </div>
              <span className="text-xs font-medium text-stone-600 mt-1">Akira</span>
            </div>
            {/* Bot message content with company cards */}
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
                        <div className="text-sm leading-relaxed whitespace-pre-wrap break-words message-content-text pb-1">
                          {introContent}
                        </div>

                        {/* Company Cards in the middle - show all companies */}
                        <div className="mt-4 space-y-3">
                          {message.panel_data!.companies
                            .map((company, idx) => (
                              <InlineCompanyCard
                                key={company.id || `${company.name}-${idx}`}
                                company={company}
                                onSave={onSaveCompany}
                                isSaved={savedCompanyIds.includes(company.id || company.name)}
                              />
                            ))}
                        </div>

                        {/* Recruiter Cards - shown after company cards */}
                        {message.panel_data?.recruiters && message.panel_data.recruiters.length > 0 && (
                          <div className="mt-6">
                            <h4 className="text-xs font-semibold text-stone-500 uppercase tracking-wide mb-3">
                              Recruiters in your industry
                            </h4>
                            <div className="space-y-3">
                              {message.panel_data.recruiters.slice(0, 3).map((recruiter) => (
                                <InlineRecruiterCard
                                  key={recruiter.id}
                                  recruiter={recruiter}
                                />
                              ))}
                            </div>
                          </div>
                        )}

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

            {/* Bottom Actions Row with smooth reveal - Bot messages only, hidden for welcome message */}
            {showActions && (
              <div className="flex items-center justify-between mt-3 opacity-0 group-hover:opacity-100 transition-all duration-300 ease-out translate-y-1 group-hover:translate-y-0">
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
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

export default MessageBubble;